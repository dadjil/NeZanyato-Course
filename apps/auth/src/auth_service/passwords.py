from pwdlib import PasswordHash
from starlette.concurrency import run_in_threadpool

_password_hash = PasswordHash.recommended()
DUMMY_HASH = _password_hash.hash("dummy-password-used-for-timing-equalization")


async def hash_password(password: str) -> str:
    return await run_in_threadpool(_password_hash.hash, password)


async def verify_password(password: str, hashed_password: str) -> bool:
    return await run_in_threadpool(_password_hash.verify, password, hashed_password)


async def verify_dummy_password(password: str) -> None:
    await run_in_threadpool(_password_hash.verify, password, DUMMY_HASH)
