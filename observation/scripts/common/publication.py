"""Publish the three observation products with scoped overwrite and rollback."""
from pathlib import Path
import os
import shutil
import tempfile


def publish(work, directory, names, overwrite):
    targets = [directory / name for name in names]
    for target in targets:
        if target.is_symlink() or (target.exists() and not target.is_file()):
            raise ValueError(f'Unsafe observation output target: {target}')
        if target.exists() and not overwrite:
            raise FileExistsError(f'Output exists and overwrite is disabled: {target}')
    backup = Path(tempfile.mkdtemp(prefix='.convert-backup-', dir=directory))
    saved, published = [], []
    try:
        for target in targets:
            if target.exists():
                target.rename(backup / target.name)
                saved.append(target)
        for target in targets:
            os.link(work / target.name, target)
            published.append(target)
    except BaseException as exc:
        for target in reversed(published):
            if target.exists() and os.path.samestat((work / target.name).stat(), target.stat(follow_symlinks=False)):
                target.unlink()
        try:
            for target in saved:
                if target.exists() or target.is_symlink():
                    raise FileExistsError(f'Recovery destination appeared: {target}')
                (backup / target.name).rename(target)
        except OSError as recovery_error:
            raise RuntimeError(f'Output recovery needs inspection; originals retained at {backup}') from recovery_error
        shutil.rmtree(backup)
        raise exc
    else:
        shutil.rmtree(backup)
