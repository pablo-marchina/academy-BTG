"""
Auditoria de repositorio — BTG Intelligence

Uso:
    python scripts/auditar_repo.py [--path DIR]

Relatorios:
    - Diretorios __pycache__ e arquivos *.pyc
    - Diretorios vazios
    - Arquivos > 10MB
    - Arquivos .tmp, .log, .bak
"""

import os
import sys


EXCLUIR_DIRS = {".git", "venv", ".venv", "node_modules", "__pycache__"}


def auditar_repo(caminho: str = "."):
    pycache_dirs = []
    pyc_files = []
    empty_dirs = []
    large_files = []
    temp_files = []
    LIMITE_MB = 10

    for root, dirs, files in os.walk(caminho):
        parts = set(root.replace("\\", "/").split("/"))
        if parts & EXCLUIR_DIRS or any(p.startswith(".") and p != "." for p in parts if p):
            continue

        for d in dirs[:]:
            if d in EXCLUIR_DIRS:
                dirs.remove(d)

        for f in files:
            fp = os.path.join(root, f)
            if f.endswith(".pyc"):
                pyc_files.append(fp)
            ext = os.path.splitext(f)[1].lower()
            if ext in (".tmp", ".log", ".bak"):
                temp_files.append(fp)
            try:
                size = os.path.getsize(fp)
                if size > LIMITE_MB * 1024 * 1024:
                    large_files.append((fp, size))
            except OSError:
                pass

        if not files:
            empty_dirs.append(root)

    total_size = sum(s for _, s in large_files)

    print("=" * 60)
    print("RELATORIO DE AUDITORIA DO REPOSITORIO")
    print("=" * 60)
    print(f"\n1. DIRETORIOS __pycache__: {len(pycache_dirs)}")
    for d in sorted(pycache_dirs):
        print(f"   {d}")
    print(f"\n2. ARQUIVOS *.pyc: {len(pyc_files)}")
    for f in sorted(pyc_files):
        print(f"   {f}")
    print(f"\n3. DIRETORIOS VAZIOS: {len(empty_dirs)}")
    for d in sorted(empty_dirs):
        print(f"   {d}")
    print(f"\n4. ARQUIVOS > {LIMITE_MB}MB: {len(large_files)}")
    for fp, size in sorted(large_files, key=lambda x: -x[1]):
        print(f"   {fp} ({size / 1024 / 1024:.1f} MB)")
    print(f"   Total: {total_size / 1024 / 1024:.1f} MB")
    print(f"\n5. ARQUIVOS TEMPORARIOS (.tmp, .log, .bak): {len(temp_files)}")
    for f in sorted(temp_files):
        print(f"   {f}")
    print("\n" + "=" * 60)
    print("RESUMO:")
    print(f"   __pycache__: {len(pycache_dirs)} dirs")
    print(f"   *.pyc: {len(pyc_files)} arquivos")
    print(f"   Vazios: {len(empty_dirs)} dirs")
    print(f"   >{LIMITE_MB}MB: {len(large_files)} arquivos ({total_size / 1024 / 1024:.1f} MB)")
    print(f"   Temporarios: {len(temp_files)} arquivos")
    print("=" * 60)


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "."
    auditar_repo(path)
