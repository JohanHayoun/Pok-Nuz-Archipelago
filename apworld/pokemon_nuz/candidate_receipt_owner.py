"""One cooperative receipt owner per local AP profile, including OFF.
Lock file is permanent. Never unlink it or use alternate profile paths.
This does not lock the emulator, external writers or the save file.
"""
import os, stat
from contextlib import contextmanager
from pathlib import Path

class OwnerUnavailable(RuntimeError): pass

def _regular_owner(s):
    return (stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_ino!=0
            and not (getattr(s,'st_file_attributes',0)&0x400))

def _same_owner(fd,path):
    a=os.fstat(fd);b=path.stat(follow_symlinks=False)
    return _regular_owner(a) and _regular_owner(b) and os.path.samestat(a,b)

@contextmanager
def claim(root):
    root=Path(root).absolute()
    path=root.with_name(root.name+'.owner.lock')
    fd=None; locked=False
    try:
        try:
            if root.parent!=root.parent.resolve(strict=True):raise OSError('noncanonical owner directory')
            if os.path.lexists(path) and not _regular_owner(path.stat(follow_symlinks=False)):raise OSError('unsafe owner path')
            fd=os.open(path,os.O_RDWR|os.O_CREAT|getattr(os,'O_NOFOLLOW',0)|getattr(os,'O_BINARY',0),0o600)
            if not _same_owner(fd,path):raise OSError('unsafe owner file')
            if os.name=='nt':
                import msvcrt
                # Windows supports a lock range extending beyond EOF.
                os.lseek(fd,0,os.SEEK_SET);msvcrt.locking(fd,msvcrt.LK_NBLCK,1)
            elif os.name=='posix':
                import fcntl
                fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            else:raise OSError('unsupported locking')
            locked=True
            if not _same_owner(fd,path):
                raise OSError('owner path changed')
        except OSError as e:raise OwnerUnavailable('receipt owner unavailable') from e
        def valid():
            nonlocal locked
            if not locked:return False
            try:locked=_same_owner(fd,path)
            except OSError:locked=False
            return locked
        yield valid
    finally:
        locked=False
        if fd is not None:os.close(fd)
