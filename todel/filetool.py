import aiofiles

async def read_file(file_path: str) -> str:
    async with aiofiles.open(file_path, mode='r', encoding='utf-8') as file:
        contents = await file.read()
    return contents

async def write_file(file_path: str, contents: str) -> None:
    async with aiofiles.open(file_path, mode='w', encoding='utf-8') as file:
        await file.write(contents)