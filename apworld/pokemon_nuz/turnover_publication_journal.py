"""Experimental durable quarantine, one journal per local client profile.
Explicit provisioning only. Never recreate a missing journal on reconnect.
SQLite FULL synchronous commits precede connector calls. This is not a proof
of emulator persistence, protection against restored files, or a release API
for uncertain writes. Use only a trusted local filesystem and a stable path.
"""
import hashlib
import json
import os
import sqlite3
import struct
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
if __package__:
    from .nuzlocke_ids import receipt_display
else:
    from nuzlocke_ids import receipt_display


@dataclass(frozen=True)
class UncertainPublication:
    identity: tuple
    prefix: tuple
    index: int
    payload: bytes


@dataclass(frozen=True)
class RollbackPublication(UncertainPublication):
    # Full original prefix retained until every affected receipt is reconciled.
    # Version 2 deliberately fails closed in older clients.
    anchor_sha: str
    anchor_generation: int
    anchor_index: int


def recovery_payload(prefix, index, slot):
    code, flags, player = prefix[index]
    return struct.pack('<HHBB', code, index+1, 1, receipt_display(code, flags, player, slot))


def rollback_record(record, index, anchor_sha, anchor_generation):
    if not 0 <= index < record.index:raise JournalError('not an earlier index')
    return RollbackPublication(record.identity,record.prefix,index,recovery_payload(record.prefix,index,record.identity[1]),anchor_sha,anchor_generation,index)


def next_recovery(record):
    if type(record) is not RollbackPublication or record.index+1>=len(record.prefix):raise JournalError('no next recovery item')
    index=record.index+1
    return RollbackPublication(record.identity,record.prefix,index,recovery_payload(record.prefix,index,record.identity[1]),record.anchor_sha,record.anchor_generation,record.anchor_index)


class JournalError(RuntimeError):
    pass


def valid_id(value):
    return isinstance(value,str) and len(value)==32 and all(c in "0123456789abcdef" for c in value)


def encode(record):
    team, slot, seed, auth = record.identity
    if (type(team) is not int or team < 0 or type(slot) is not int or slot <= 0
        or not isinstance(seed, str) or not seed or not isinstance(auth, bytes) or len(auth) != 16
        or type(record.index) is not int or not 0 <= record.index < 65535
        or not isinstance(record.prefix, tuple) or not record.index+1 <= len(record.prefix) <= 65535
        or not isinstance(record.payload, bytes) or len(record.payload) != 6):
        raise JournalError('invalid record')
    if any(not isinstance(i, tuple) or len(i) != 3 or any(type(v) is not int for v in i)
           or not 0 <= i[0] <= 65535 or i[1] < 0 or i[2] < 0 for i in record.prefix):  # player 0 = server
        raise JournalError('invalid prefix')
    code, flags, player = record.prefix[record.index]
    if code > 65535 or record.payload not in {struct.pack('<HHBB', code, record.index+1, 1, d) for d in
                                     (receipt_display(code, flags, player, slot), int(bool(flags&1) or player==slot))}:
        # Same notice rule as the publisher (C252 shows every Nuzlocke Pokemon), plus the
        # older rule for records kept by an earlier client. A mismatch here blocked every
        # later received item (C272).
        raise JournalError('payload mismatch')
    fields=[1, team, slot, seed, auth.hex(), record.prefix, record.index, record.payload.hex()]
    if type(record) is RollbackPublication:
        if (len(record.prefix)<2 or not isinstance(record.anchor_sha,str) or len(record.anchor_sha)!=64
            or any(c not in '0123456789abcdef' for c in record.anchor_sha)
            or type(record.anchor_generation) is not int or not 0<=record.anchor_generation<=0xffffffff
            or type(record.anchor_index) is not int or not 0<=record.anchor_index<=record.index
            or record.anchor_index>=len(record.prefix)-1):raise JournalError('invalid rollback evidence')
        fields[0]=2;fields.extend([record.anchor_sha,record.anchor_generation,record.anchor_index])
    elif type(record) is not UncertainPublication or len(record.prefix)!=record.index+1:
        raise JournalError('invalid ordinary prefix')
    return json.dumps(fields,ensure_ascii=True,separators=(',', ':')).encode('ascii')


def decode(blob):
    try:
        version, team, slot, seed, auth, prefix, index, payload, *extra = json.loads(blob)
        args=((team,slot,seed,bytes.fromhex(auth)),tuple(tuple(i) for i in prefix),index,bytes.fromhex(payload))
        if type(version) is not int:raise ValueError('version')
        if version==1 and not extra:r=UncertainPublication(*args)
        elif version==2 and len(extra)==3:r=RollbackPublication(*args,*extra)
        else:raise ValueError('version')
        if encode(r) != blob: raise ValueError('noncanonical')
        return r
    except (ValueError,TypeError,AttributeError,OverflowError,UnicodeError) as e:
        raise JournalError('invalid journal contents') from e


class PublicationJournal:
    def __init__(self, path, expected_id=None):
        self.path = Path(path).absolute()
        if expected_id is not None and not valid_id(expected_id):
            raise JournalError("invalid journal identity")
        self.expected_id = expected_id

    @classmethod
    def provision(cls, path):
        """Explicit first-use creation. Refuse existing paths, including empty files."""
        journal = cls(path, uuid.uuid4().hex)
        fd = os.open(journal.path, os.O_CREAT|os.O_EXCL|os.O_WRONLY, 0o600)
        os.close(fd)
        with journal._connect() as con:
            con.execute('BEGIN IMMEDIATE')
            con.execute('CREATE TABLE identity (id TEXT NOT NULL)')
            con.execute('INSERT INTO identity VALUES(?)',(journal.expected_id,))
            con.execute('CREATE TABLE state (id INTEGER PRIMARY KEY CHECK(id=1), version INTEGER NOT NULL, token TEXT, payload BLOB, digest TEXT)')
            con.execute('INSERT INTO state VALUES(1,1,NULL,NULL,NULL)')
            con.commit()
        return journal

    @contextmanager
    def _connect(self):
        con = None
        try:
            # mode=rw is deliberate: deletion must block, not silently create an empty ledger.
            con = sqlite3.connect(self.path.as_uri()+'?mode=rw',uri=True,timeout=0.25)
            con.execute('PRAGMA synchronous=FULL')
            if con.execute('PRAGMA journal_mode').fetchone()[0] != 'delete':
                raise JournalError('unexpected journal mode')
            yield con
        except (sqlite3.Error,OSError) as e:
            raise JournalError('journal unavailable') from e
        finally:
            if con is not None: con.close()

    def _row(self,con):
        identities = con.execute("SELECT id FROM identity").fetchall()
        if len(identities)!=1 or not valid_id(identities[0][0]):
            raise JournalError("invalid journal identity")
        observed = identities[0][0]
        if self.expected_id is None:
            self.expected_id = observed  # diagnostic constructor only; profile pins across restart
        elif self.expected_id != observed:
            raise JournalError("journal identity mismatch")
        rows = con.execute('SELECT id,version,token,payload,digest FROM state').fetchall()
        if len(rows) != 1 or rows[0][:2] != (1,1): raise JournalError('unexpected journal schema or version')
        _,_,token,blob,digest = rows[0]
        if (token,blob,digest) == (None,None,None): return None
        if (not isinstance(token,str) or len(token)!=32 or any(c not in '0123456789abcdef' for c in token)
            or not isinstance(blob,bytes) or digest != hashlib.sha256(blob).hexdigest()):
            raise JournalError('damaged journal record')
        return token,decode(blob)

    def load(self):
        with self._connect() as con:
            con.execute("BEGIN")
            return self._row(con)

    def reserve(self, record):
        if type(record) is not UncertainPublication:raise JournalError('ordinary reservation required')
        blob=encode(record);token=uuid.uuid4().hex
        with self._connect() as con:
            con.execute('BEGIN IMMEDIATE')
            if self._row(con) is not None: return None
            con.execute('UPDATE state SET token=?,payload=?,digest=? WHERE id=1',(token,blob,hashlib.sha256(blob).hexdigest()))
            con.commit()
        return token

    def replace_recovery(self, token, old, new):
        """CAS a certified rewind or next ACK within the SAME full prefix.
        The caller must prove a clean native reload for rewind, or a guarded
        matching ACK for advance. SQLite transaction retains the full original
        prefix at all times. No native writes or save acknowledgement here.
        """
        if type(new) is not RollbackPublication or new.identity!=old.identity or new.prefix!=old.prefix:
            raise JournalError('recovery prefix changed')
        if new.index<old.index:
            if new.anchor_index!=new.index:raise JournalError('bad rewind evidence')
        elif type(old) is RollbackPublication and new==next_recovery(old):pass
        else:raise JournalError('invalid recovery transition')
        blob=encode(new)
        with self._connect() as con:
            con.execute('BEGIN IMMEDIATE')
            if self._row(con)!=(token,old):return False
            con.execute('UPDATE state SET payload=?,digest=? WHERE id=1',(blob,hashlib.sha256(blob).hexdigest()))
            con.commit()
        return True

    def finish_definitive(self, token, record):
        """Only for the same in-flight write's definite connector response.
        Never call to resolve a historical uncertain publication from RAM.
        """
        if type(record) is RollbackPublication:raise JournalError('recovery requires native acknowledgement')
        with self._connect() as con:
            con.execute('BEGIN IMMEDIATE')
            if self._row(con) != (token,record): return False
            con.execute('UPDATE state SET token=NULL,payload=NULL,digest=NULL WHERE id=1')
            con.commit()
        return True

    def finish_reconciled(self, token, record):
        """Only after the caller establishes the ordered transport barrier and
        matching guarded native state. Not a durable save acknowledgement.
        Exact-record CAS prevents clearing a different reservation.
        """
        if type(record) is RollbackPublication and record.index+1!=len(record.prefix):
            raise JournalError('unreplayed prefix remains')
        with self._connect() as con:
            con.execute('BEGIN IMMEDIATE')
            if self._row(con) != (token,record): return False
            con.execute('UPDATE state SET token=NULL,payload=NULL,digest=NULL WHERE id=1')
            con.commit()
        return True
