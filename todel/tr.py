import asyncio
from datetime import datetime
from pathlib import Path


async def list_directory(path: str, pattern: str = None, recursive: bool = False) -> dict:
    """Просмотр содержимого директории с метаданными.

    Args:
        path:      путь к директории
        pattern:   glob-фильтр (например "*.json", "*.py")
        recursive: рекурсивный обход подпапок

    Returns:
        dict с ключами: path, count, entries[]
        Каждый entry: name, type ("file"|"dir"), size, mtime
    """
    p = Path(path)
    if not p.exists() or not p.is_dir():
        raise FileNotFoundError(f"Директория не найдена: {path}")

    def _collect(target: Path, pat: str | None, rec: bool):
        entries = []

        if rec and not pat:
            it = target.rglob("*")
        elif pat:
            it = target.glob(pat)
        else:
            it = target.iterdir()

        for item in sorted(it):
            try:
                st = item.stat()
                entries.append({
                    "name": str(item.relative_to(target)),
                    "type": "dir" if item.is_dir() else "file",
                    "size": st.st_size,
                    "mtime": datetime.fromtimestamp(st.st_mtime).isoformat(),
                })
            except (OSError, PermissionError):
                entries.append({
                    "name": str(item.relative_to(target)),
                    "type": "unknown",
                    "size": None,
                    "mtime": None,
                })
        return entries

    # Используем asyncio.to_thread для асинхронной обёртки синхронной функции
    entries = await asyncio.to_thread(_collect, p, pattern, recursive)

    return {
        "path": str(p),
        "count": len(entries),
        "entries": entries,
    }


async def _demo():
    result = await list_directory(r"C:\Users\Anton\aibot")
    print(f"Всего: {result['count']}")
    for e in result["entries"]:
        icon = "📁" if e["type"] == "dir" else "📄"
        size_str = f"{e['size']:,} байт" if e['size'] is not None else "?"
        print(f"  {icon} {e['name']}  [{size_str}]  mtime: {e['mtime']}")


if __name__ == "__main__":
    asyncio.run(_demo())