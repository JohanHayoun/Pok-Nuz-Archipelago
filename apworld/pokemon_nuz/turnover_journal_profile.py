"""Experimental explicit local profile for the alpha11 client overlay.
No automatic provisioning, repair or quarantine release. One journal for this
local OS user, not one per seed; a different game cannot bypass a pending one.
An entire deleted/restored profile or a cloned ID is outside this trust model.
"""
import json, os
from pathlib import Path
if __package__:
    from .turnover_publication_journal import PublicationJournal, JournalError, valid_id
else:
    from turnover_publication_journal import PublicationJournal, JournalError, valid_id


def default_root():
    return Path.home()/'.archipelago-nuzlocke-turnover'


def provision_profile(root):
    """Explicit first use only. Partial failure leaves a blocked directory."""
    root=Path(root).absolute()
    root.mkdir(mode=0o700,parents=False,exist_ok=False)
    journal=PublicationJournal.provision(root/'publication.sqlite')
    payload=json.dumps({'version':1,'journal_id':journal.expected_id},sort_keys=True).encode('ascii')
    fd=os.open(root/'profile.json',os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    with os.fdopen(fd,'wb') as f:
        f.write(payload);f.flush();os.fsync(f.fileno())
    # Best-effort directory sync not claimed on platforms without O_DIRECTORY.
    if hasattr(os,'O_DIRECTORY'):
        fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    return journal


def open_profile(root):
    root=Path(root).absolute()
    try:
        with (root/'profile.json').open('rb') as f:raw=f.read(1025)
        if len(raw)>1024:raise JournalError('oversize profile')
        data=json.loads(raw)
        if (type(data) is not dict or set(data)!={'version','journal_id'}
            or type(data['version']) is not int or data['version']!=1 or not valid_id(data['journal_id'])):
            raise JournalError('invalid profile')
        journal=PublicationJournal(root/'publication.sqlite',data['journal_id'])
        journal.load()
        return journal
    except (OSError,ValueError,TypeError) as e:
        raise JournalError('profile unavailable') from e


def attach_profile(client, root=None):
    """Called before the candidate/legacy dispatch, including mode off.
    No disk writes. An already observed profile cannot silently disappear or
    change binding in this instance. Directly injected journals are retained
    only when no profile exists (legacy synthetic tests).
    """
    root=Path(default_root() if root is None else root).absolute()
    previous=getattr(client,'_turnover_profile_binding',None)
    try:
        # lstat distinguishes absence from permission errors and broken links.
        try:root.lstat()
        except FileNotFoundError:
            if previous is not None or getattr(client,'_turnover_profile_seen',False):
                raise JournalError('profile disappeared')
            client._turnover_profile_blocked=False
            return 'unconfigured'
        client._turnover_profile_seen=True
        journal=open_profile(root)
        binding=(root,journal.expected_id)
        if previous is not None and previous!=binding:raise JournalError('profile changed')
        current=getattr(client,'_turnover_publication_journal',None)
        if current is not None and (current.path!=journal.path or current.expected_id!=journal.expected_id):
            raise JournalError('journal changed')
        client._turnover_profile_binding=binding
        if current is None:client._turnover_publication_journal=journal
        client._turnover_profile_blocked=False
        return 'attached'
    except (JournalError,OSError):
        client._turnover_profile_seen=True
        client._turnover_profile_blocked=True
        return 'blocked'
