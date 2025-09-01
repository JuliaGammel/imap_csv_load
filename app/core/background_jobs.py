import asyncio
from concurrent.futures import ProcessPoolExecutor

from app.services import connect_imap, search_unseen, get_message_if_csv, handle_email


async def start_loading_prices(exec_pool: ProcessPoolExecutor) -> None:
    """
    Функция для запуска блокирующей функции в пуле.

    Parameters
    ----------
    executor : concurrent.futures.ProcessPoolExecutor
        Пул процессов
    """
    loop = asyncio.get_running_loop()

    # Блокирующие IMAP операции будут в отдельном потоке, чтобы не блокировать основной event loop
    def sync_imap_part():
        mail = connect_imap()
        unread_uids = search_unseen(mail)
        messages = []
        for uid in unread_uids:
            msg = get_message_if_csv(mail, uid)
            if msg:
                messages.append(msg)
        mail.logout()
        return messages

    # run_in_executor при None просто возьмёт стандартный ThreadPoolExecutor
    messages_to_process = await loop.run_in_executor(None, sync_imap_part)

    # Когда есть сообщения - можем запустить обработку уже в текущем event loop
    tasks = []
    for msg in messages_to_process:
        tasks.append(handle_email(msg, exec_pool))

    if tasks:
        await asyncio.gather(*tasks)
