import asyncio
import email
import imaplib
import os
import ssl
from concurrent.futures import ProcessPoolExecutor
from email.message import Message
from typing import AsyncIterator, List, Optional, Tuple

from dotenv import load_dotenv
from fastapi import HTTPException

from app.services.csv_parser import process_csv_attachment
from app.services.suppliers import get_supplier_by_email


load_dotenv()

# ----------- Константы окружения -----------
IMAP_SERVER = os.getenv("IMAP_SERVER")
IMAP_USERNAME = os.getenv("IMAP_USERNAME")
IMAP_PASSWORD = os.getenv("IMAP_PASSWORD")
# Можем выбрать папку
IMAP_FOLDER = os.getenv("IMAP_FOLDER", "INBOX")


def connect_imap() -> imaplib.IMAP4_SSL:
    """
    Устанавливает соединение с IMAP-сервером и проходит аутентификацию.

    Returns
    -------
    imaplib.IMAP4_SSL
        IMAP-подключение.
    """
    try:
        imap_client: imaplib.IMAP4_SSL = imaplib.IMAP4_SSL(
            IMAP_SERVER, ssl_context=ssl.create_default_context()
        )
        imap_client.login(IMAP_USERNAME, IMAP_PASSWORD)
        return imap_client

    except imaplib.IMAP4.error as e:
        raise HTTPException(
            status_code=401,
            detail="Ошибка аутентификации при подключении к IMAP-серверу."
        )

    except Exception as e:
        # 503 — сервис временно недоступен (обычно если проблемы с сетью и т.п.)
        raise HTTPException(
            status_code=503,
            detail="Не удалось подключиться к IMAP-серверу."
        )


def search_unseen(imap_client: imaplib.IMAP4_SSL) -> List[bytes]:
    """
    Возвращает список UID непрочитанных писем в выбранной папке.

    Parameters
    ----------
    imap_client : imaplib.IMAP4_SSL
        IMAP-подключение.

    Returns
    -------
    List[bytes]
        Список UID в формате bytes.
    """
    # Выбираем папку для чтения
    imap_client.select(IMAP_FOLDER)
    # Можно будет добавить логику поиска по отправителю (например, по поставщикам), по умолчанию ищем непрочитанные

    status: str
    data: List[bytes]
    status, data = imap_client.uid("search", None, "UNSEEN")
    if status != "OK":
        raise RuntimeError("Ошибка поиска непрочитанных сообщений.")

    return data[0].split()


def get_message_if_csv(imap: imaplib.IMAP4_SSL, uid: bytes) -> Optional[Message]:
    """
    Загружает письмо, если в нем есть CSV файлы.

    Parameters
    ----------
    imap_client : imaplib.IMAP4_SSL
        IMAP-подключение.
    uid : bytes
        UID письма.

    Returns
    -------
    Optional[email.message.Message]
        Объект письма или None, если нет CSV файла внутри.
    """
    status: str
    data: List[Tuple[bytes, bytes]]
    status, data = imap.uid("fetch", uid, "(BODYSTRUCTURE)")

    if status != "OK":
        raise RuntimeError(f"Не удалось загрузить письмо, UID={uid.decode()}")

    bodystruct_bytes = data[0][0] if isinstance(data[0], tuple) else data[0]

    if b'CSV' not in bodystruct_bytes.upper():
        return None

    # CSV найден — загружаем письмо полностью
    status, full_data = imap.uid('fetch', uid, '(RFC822)')
    if status != 'OK':
        raise RuntimeError(f'Не удалось загрузить письмо, UID={uid.decode()}')

    raw_email_bytes: bytes = (full_data[0][1] if isinstance(full_data[0], tuple) else full_data[0])
    return email.message_from_bytes(raw_email_bytes)


def extract_attachments(msg: Message) -> List[bytes]:
    """
    Извлекает все CSV-вложения из письма. Ожидается, что в нём есть csv файл.

    Parameters
    ----------
    msg : email.message.Message
        Письмо.

    Returns
    -------
    List[bytes]
        Список содержимого CSV-файлов в виде байтов.
    """
    csv_payloads: List[bytes] = []

    for part in msg.walk():
        if part.get_content_maintype() == "multipart":
            continue

        content_type: str = part.get_content_type()
        filename: Optional[str] = part.get_filename()

        if content_type == "text/csv" or (filename and filename.lower().endswith(".csv")):
            csv_payloads.append(part.get_payload(decode=True))

    return csv_payloads


async def fetch_attachment_stream(part: Message, chunk_size: int = 64 * 1024) -> AsyncIterator[bytes]:
    """
    Асинхронно отдаёт CSV-вложение частями.

    Parameters
    ----------
    part : email.message.Message
        Часть письма с вложением.
    chunk_size : int, optional
        Размер чанка в байтах (по умолчанию 64 КБ).

    Yields
    ------
    AsyncIterator[bytes]
        Поток байтов вложенного файла.
    """
    payload = part.get_payload(decode=True)

    # Проверяем бинарное ли вложение
    if not isinstance(payload, bytes):
        return

    # Отдаём байты по частям (чанками)
    offset = 0
    while offset < len(payload):
        chunk = payload[offset:offset + chunk_size]
        yield chunk
        offset += chunk_size
        # Добавлено для избежания блокировки event loop на больших файлах при быстрой итерации в памяти
        await asyncio.sleep(0)


async def handle_email(msg: Message, executor: ProcessPoolExecutor) -> None:
    """
    Обработчик письма, парсит CVS-вложения.

    Parameters
    ----------
    msg : email.message.Message
        Письмо, предполагает наличие CSV-файлов.
    executor : concurrent.futures.ProcessPoolExecutor
        Пул для CPU-bound задач.

    Returns
    -------
    None
    """
    sender: str = email.utils.parseaddr(msg.get("From"))[1]
    # Получаем поставщика, чтобы забрать маппинг колонок
    supplier = await get_supplier_by_email(sender)

    tasks: List[asyncio.Task[None]] = []

    for part in msg.walk():
        if part.get_content_maintype() == "multipart":
            continue

        content_type: str = part.get_content_type()
        filename: Optional[str] = part.get_filename()

        if content_type == "text/csv" or (filename and filename.lower().endswith(".csv")):
            # Если есть CVS-вложение, то стартуем задачу на обработку файла
            tasks.append(asyncio.create_task(process_csv_attachment(fetch_attachment_stream(part),
                                                                    supplier.mapping,
                                                                    executor)))
    if tasks:
        await asyncio.gather(*tasks)
