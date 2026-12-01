"""Exact preflight for a final Cloudflare Pages upload directory.

No network calls, remote deployment, file deletion or automatic archive GC.
This accounts for every file in the provided directory, including frontend,
mutable entrances, manifests, retained releases and hidden files.
"""
from pathlib import Path
import os
import stat
from collections import Counter
from protocol.strict import fail

def pages_capacity(root,*,max_files=20000,reserve_files=4000,max_file_bytes=25*1024*1024):
    root=Path(root)
    if root.is_symlink() or not root.is_dir():
        fail("upload root must be a real directory")
    if type(max_files) is not int or not 1<=max_files<=1000000:
        fail("invalid platform file limit")
    if type(reserve_files) is not int or not 0<=reserve_files<max_files:
        fail("invalid file reserve")
    if type(max_file_bytes) is not int or max_file_bytes<1:
        fail("invalid per-file limit")
    counts=Counter();sizes=Counter();n=total=largest=oversize=0
    largest_path=None;oversize_examples=[]
    def walk_error(e):raise e
    for base,dirs,files in os.walk(root,followlinks=False,onerror=walk_error):
        dirs.sort();files.sort()
        for d in dirs:
            if (Path(base)/d).is_symlink():fail("symlink in upload tree")
        for name in files:
            p=Path(base)/name;s=p.lstat()
            if not stat.S_ISREG(s.st_mode):fail("non-regular upload asset")
            relative=p.relative_to(root).as_posix()
            role=relative.split("/",1)[0] if "/" in relative else "(root)"
            counts[role]+=1;sizes[role]+=s.st_size
            n+=1;total+=s.st_size
            if largest_path is None or s.st_size>largest:
                largest=s.st_size;largest_path=relative
            if s.st_size>max_file_bytes:
                oversize+=1
                if len(oversize_examples)<20:oversize_examples.append(relative)
    usable=max_files-reserve_files
    return {"files":n,"bytes":total,"platform_file_limit":max_files,
            "reserved_files":reserve_files,"usable_file_budget":usable,
            "remaining_files":max_files-n,"remaining_reserved_budget":usable-n,
            "largest_file_bytes":largest,"largest_file_path":largest_path,
            "max_file_bytes":max_file_bytes,"oversized_files":oversize,
            "oversized_examples":oversize_examples,
            "files_by_directory":dict(sorted(counts.items())),
            "bytes_by_directory":dict(sorted(sizes.items())),
            "within_platform_limits":n<=max_files and oversize==0,
            "fits_reserved_budget":n<=usable and oversize==0}
