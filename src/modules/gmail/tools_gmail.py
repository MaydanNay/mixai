# src/modules/gmail/tools_gmail.py

import os
import re
import time
import httpx
import base64
import logging
from urllib.parse import quote
from typing import Optional, List
from email.mime.text import MIMEText

from src.database.db_connection import db_conn
from src.modules.bots.agent_tools import _register_tool_use
from src.modules.gmail.gmail_oauth import gmail_request

GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")
CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET")

def _b64url_decode(s: str) -> bytes:
    s = s or ""
    s = s.replace("-", "+").replace("_", "/")
    pad = len(s) % 4
    if pad:
        s += "=" * (4 - pad)
    return base64.b64decode(s)

def _extract_body_from_parts(parts: List[dict], prefer_html: bool = False) -> str:
    if not parts:
        return ""
    
    out = []
    for p in parts:
        mime = p.get("mimeType", "")
        body = p.get("body", {})
        data = body.get("data")
        if data:
            try:
                decoded = _b64url_decode(data).decode(errors="replace")
            except Exception:
                decoded = ""
            if prefer_html and mime == "text/html":
                return decoded
            if mime in ("text/plain",):
                out.append(decoded)
        if p.get("parts"):
            nested = _extract_body_from_parts(p["parts"], prefer_html=prefer_html)
            if nested:
                if prefer_html:
                    return nested
                out.append(nested)
    return "\n".join(out).strip()


async def list_messages(
    business_id: str,
    q: Optional[str] = None,
    label_ids: Optional[List[str]] = None,
    max_results: int = 10,
    prefer_html: bool = False,
    last_tools_used: Optional[list] = None
) -> dict:
    """Вернёт список сообщений с базовой информацией и телом (до max_results).
    Параметры: business_id, q (Gmail search query), label_ids (['INBOX']), max_results.
    """
    params = {"maxResults": max_results}
    if q:
        params["q"] = q
    if label_ids:
        params["labelIds"] = label_ids

    try:
        resp = await gmail_request(
            user_identifier = str(business_id), 
            method = "GET", 
            url = "https://gmail.googleapis.com/gmail/v1/users/me/messages", 
            params = params
        )
        if resp.status_code == 401:
            return {"ok": False, "error": "unauthorized", "status": 401, "detail": "access_token_invalid"}
        resp.raise_for_status()
        body = resp.json() or {}
    except httpx.HTTPStatusError as e:
        return {"ok": False, "error": "list_failed", "status": e.response.status_code, "body": e.response.text}
    except Exception as e:
        return {"ok": False, "error": "http_error", "detail": str(e)}

    msgs = body.get("messages") or []
    results = []
    for m in msgs[:max_results]:
        mid = m.get("id")
        if not mid: 
            continue

        try:
            r = await gmail_request(
                user_identifier = str(business_id), 
                method = "GET", 
                url = f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{mid}", 
                params = {"format": "full"}
            )
            r.raise_for_status()
            mj = r.json()
        except Exception:
            continue

        headers = {h.get("name"): h.get("value") for h in (mj.get("payload", {}).get("headers") or [])}
        snippet = mj.get("snippet")
        internal_date = mj.get("internalDate")
        body_text = ""
        payload = mj.get("payload", {})
        if payload:
            if payload.get("body", {}).get("data"):
                try:
                    body_text = _b64url_decode(payload["body"]["data"]).decode(errors="replace")
                except Exception:
                    body_text = ""
            else:
                body_text = _extract_body_from_parts(payload.get("parts") or [], prefer_html=prefer_html)

        results.append({
            "id": mid,
            "threadId": mj.get("threadId"),
            "snippet": snippet,
            "internalDate": internal_date,
            "from": headers.get("From"),
            "to": headers.get("To"),
            "subject": headers.get("Subject"),
            "headers": headers,
            "body": body_text,
            "raw": None 
        })

    if last_tools_used is not None:
        _register_tool_use(last_tools_used, {"id": f"list_messages_{int(time.time())}", "tool": "list_messages", "title": f"list q={q}", "text": f"count={len(results)}"})

    return {"ok": True, "count": len(results), "messages": results}


async def get_message(
    business_id: str,
    message_id: str,
    format: str = "full",
    prefer_html: bool = False,
    last_tools_used: Optional[list] = None
) -> dict:
    """Получить одно сообщение по id. format как в Gmail API.
    Возвращает распарсенный body и headers.
    """
    try:
        resp = await gmail_request(
            user_identifier = str(business_id), 
            method = "GET", 
            url = f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{message_id}", 
            params = {"format": format}
        )
        resp.raise_for_status()
        mj = resp.json()
    except httpx.HTTPStatusError as e:
        return {"ok": False, "error": "get_failed", "status": e.response.status_code, "body": e.response.text}
    except Exception as e:
        return {"ok": False, "error": "http_error", "detail": str(e)}

    headers = {h.get("name"): h.get("value") for h in (mj.get("payload", {}).get("headers") or [])}
    payload = mj.get("payload", {})
    body_text = ""
    if payload:
        if payload.get("body", {}).get("data"):
            try:
                body_text = _b64url_decode(payload["body"]["data"]).decode(errors="replace")
            except Exception:
                body_text = ""
        else:
            body_text = _extract_body_from_parts(payload.get("parts") or [], prefer_html=prefer_html)

    if last_tools_used is not None:
        _register_tool_use(last_tools_used, {"id": f"get_message_{int(time.time())}", "tool": "get_message", "title": headers.get("Subject", ""), "text": f"id={message_id}"})

    return {"ok": True, "message": {"id": mj.get("id"), "threadId": mj.get("threadId"), "snippet": mj.get("snippet"), "internalDate": mj.get("internalDate"), "headers": headers, "body": body_text, "raw": mj if format == "raw" else None}}


async def send_email(
    business_id: str,
    to: str,
    subject: str,
    body: str,
    html: bool = False,
    last_tools_used: Optional[list] = None
) -> dict:
    """Отправляет письмо через Gmail аккаунт, связанный с business_id.
    Возвращает dict { ok: bool, info: ... }
    """
    # Извлкаем OAuth из БД
    rows = await db_conn.execute_query("""
        SELECT provider_user_id 
        FROM auth.oauth_accounts 
        WHERE user_id = $1 AND provider = 'gmail' 
        LIMIT 1
    """, params=(str(business_id,),), fetch=True)
    if not rows:
        return {"ok": False, "error": "no_gmail_account"}
    
    provider_email = rows[0].get("provider_user_id") or "me"

    # Сформируем raw письмо
    msg = MIMEText(body, 'html' if html else 'plain', 'utf-8')
    msg['To'] = to
    msg['From'] = provider_email
    msg['Subject'] = subject
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()

    # Отправить через Gmail API
    try:
        r = await gmail_request(
            user_identifier = str(business_id), 
            method = "POST", 
            url = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send", 
            json = {"raw": raw}, timeout=20.0)
        r.raise_for_status()
        j = r.json()
        if last_tools_used is not None:
            _register_tool_use(last_tools_used, {"id": f"send_email_{int(time.time())}", "tool": "send_email", "title": subject, "text": f"to={to}"})
        return {"ok": True, "message_id": j.get("id"), "response": j}
    except httpx.HTTPStatusError as e:
        return {"ok": False, "error": "gmail_send_failed", "status": e.response.status_code, "body": e.response.text}
    except Exception as e:
        return {"ok": False, "error": "unexpected", "detail": str(e)}
    

async def trash_message(
    business_id: str,
    message_id: str,
    last_tools_used: Optional[list] = None
) -> dict:
    """Перемещает сообщение в корзину"""
    # validate message_id early
    if not message_id or not isinstance(message_id, str):
        return {"ok": False, "error": "invalid_message_id", "detail": "message_id is missing"}
    # simple allowed-chars check (Gmail ids are base64-like)
    if not re.match(r'^[A-Za-z0-9_\-]+$', message_id):
        return {"ok": False, "error": "invalid_message_id", "detail": f"invalid id value: {message_id}"}

    try:
        r = await gmail_request(
            user_identifier = str(business_id),
            method = "POST",
            url = f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{message_id}/trash"
        )
        r.raise_for_status()
        if last_tools_used is not None:
            _register_tool_use(last_tools_used, {"id": f"trash_message_{int(time.time())}", "tool": "trash_message", "title": message_id, "text": f"trash {message_id}"})
        return {"ok": True}
    except httpx.HTTPStatusError as e:
        return {"ok": False, "error": "trash_failed", "status": e.response.status_code, "body": e.response.text}
    except Exception as e:
        return {"ok": False, "error": "unexpected", "detail": str(e)}


async def delete_message(
    business_id: str,
    message_id: str,
    last_tools_used: Optional[list] = None
) -> dict:
    """Удаляет сообщения навсегда"""
    try:
        r = await gmail_request(
            user_identifier = str(business_id),
            method = "DELETE",
            url = f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{message_id}"
        )
        r.raise_for_status()
        if last_tools_used is not None:
            _register_tool_use(last_tools_used, {"id": f"delete_message_{int(time.time())}", "tool": "delete_message", "title": message_id, "text": f"delete {message_id}"})
        return {"ok": True}
    except httpx.HTTPStatusError as e:
        return {"ok": False, "error": "delete_failed", "status": e.response.status_code, "body": e.response.text}
    except Exception as e:
        return {"ok": False, "error": "unexpected", "detail": str(e)}


async def batch_delete_messages(
    business_id: str,
    message_ids: List[str],
    last_tools_used: Optional[list] = None
) -> dict:
    """Массовое удаление сообщений. 
    Передать list of ids.
    """
    if not message_ids:
        return {"ok": False, "error": "no_ids"}
    try:
        r = await gmail_request(
            user_identifier = str(business_id),
            method = "POST",
            url = "https://gmail.googleapis.com/gmail/v1/users/me/messages/batchDelete",
            json = {"ids": message_ids}
        )
        r.raise_for_status()
        if last_tools_used is not None:
            _register_tool_use(last_tools_used, {"id": f"batch_delete_{int(time.time())}", "tool": "batch_delete_messages", "title": f"batch_delete {len(message_ids)}", "text": f"ids={len(message_ids)}"})
        return {"ok": True, "deleted_count": len(message_ids)}
    except httpx.HTTPStatusError as e:
        return {"ok": False, "error": "batch_delete_failed", "status": e.response.status_code, "body": e.response.text}
    except Exception as e:
        return {"ok": False, "error": "unexpected", "detail": str(e)}


async def modify_message_labels(
    business_id: str,
    message_id: str,
    add_label_ids: Optional[List[str]] = None,
    remove_label_ids: Optional[List[str]] = None,
    last_tools_used: Optional[list] = None
) -> dict:
    """Добавить / удалить ярлыки у сообщения. 
    Возвращает обновлённый message resource.
    """
    body = {}
    if add_label_ids:
        body["addLabelIds"] = add_label_ids
    if remove_label_ids:
        body["removeLabelIds"] = remove_label_ids
    if not body:
        return {"ok": False, "error": "nothing_to_modify"}

    try:
        r = await gmail_request(
            user_identifier = str(business_id),
            method = "POST",
            url = f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{message_id}/modify",
            json = body
        )
        r.raise_for_status()
        mj = r.json()
        if last_tools_used is not None:
            _register_tool_use(last_tools_used, {"id": f"modify_labels_{int(time.time())}", "tool": "modify_message_labels", "title": message_id, "text": f"add={add_label_ids} remove={remove_label_ids}"})
        return {"ok": True, "message": mj}
    except httpx.HTTPStatusError as e:
        return {"ok": False, "error": "modify_failed", "status": e.response.status_code, "body": e.response.text}
    except Exception as e:
        return {"ok": False, "error": "unexpected", "detail": str(e)}


async def list_labels(
    business_id: str,
    last_tools_used: Optional[list] = None
) -> dict:
    """Возвращает список ярлыков аккаунта."""
    try:
        r = await gmail_request(
            user_identifier = str(business_id),
            method = "GET",
            url = "https://gmail.googleapis.com/gmail/v1/users/me/labels"
        )
        r.raise_for_status()
        j = r.json()
        labels = j.get("labels", [])
        if last_tools_used is not None:
            _register_tool_use(last_tools_used, {"id": f"list_labels_{int(time.time())}", "tool": "list_labels", "title": "labels", "text": f"count={len(labels)}"})
        return {"ok": True, "labels": labels}
    except httpx.HTTPStatusError as e:
        return {"ok": False, "error": "list_labels_failed", "status": e.response.status_code, "body": e.response.text}
    except Exception as e:
        return {"ok": False, "error": "unexpected", "detail": str(e)}


async def get_label(
    business_id: str,
    label_id: str,
    last_tools_used: Optional[list] = None
) -> dict:
    try:
        r = await gmail_request(
            user_identifier = str(business_id),
            method = "GET",
            url = f"https://gmail.googleapis.com/gmail/v1/users/me/labels/{label_id}"
        )
        r.raise_for_status()
        j = r.json()
        if last_tools_used is not None:
            _register_tool_use(last_tools_used, {"id": f"get_label_{int(time.time())}", "tool": "get_label", "title": label_id, "text": label_id})
        return {"ok": True, "label": j}
    except httpx.HTTPStatusError as e:
        return {"ok": False, "error": "get_label_failed", "status": e.response.status_code, "body": e.response.text}
    except Exception as e:
        return {"ok": False, "error": "unexpected", "detail": str(e)}


async def create_label(
    business_id: str,
    name: str,
    labelListVisibility: str = "labelShow",
    messageListVisibility: str = "show",
    last_tools_used: Optional[list] = None
) -> dict:
    """Создать ярлык. Вернёт объект ярлыка от Gmail."""
    if not name:
        return {"ok": False, "error": "missing_name"}
    body = {
        "name": name,
        "labelListVisibility": labelListVisibility,
        "messageListVisibility": messageListVisibility
    }
    try:
        r = await gmail_request(
            user_identifier = str(business_id),
            method = "POST",
            url = "https://gmail.googleapis.com/gmail/v1/users/me/labels",
            json = body
        )
        r.raise_for_status()
        j = r.json()
        if last_tools_used is not None:
            _register_tool_use(last_tools_used, {"id": f"create_label_{int(time.time())}", "tool": "create_label", "title": name, "text": name})
        return {"ok": True, "label": j}
    except httpx.HTTPStatusError as e:
        return {"ok": False, "error": "create_label_failed", "status": e.response.status_code, "body": e.response.text}
    except Exception as e:
        return {"ok": False, "error": "unexpected", "detail": str(e)}


async def delete_label(
    business_id: str,
    label_id: str,
    last_tools_used: Optional[list] = None
) -> dict:
    """Удалить ярлык.
    Поддерживает как реальные labelId (Label_2), так и попытку передать имя
    Если передано имя и первичный DELETE вернул 404 — пытались резолвить.
    Улучшено: если вход не выглядит как labelId — резолвим заранее.
    """
    if not label_id:
        return {"ok": False, "error": "missing_label_id"}

    # системные ярлыки обычно UPPERCASE / CATEGORY_... , пользовательские — Label_<num> или произвольное имя
    looks_like_real_id = bool(re.match(r'^(Label_\d+|[A-Z0-9_]+)$', str(label_id)))
    if not looks_like_real_id:
        try:
            found = await label_name_to_id(business_id, label_id)
            if found.get("ok"):
                label_id = found["label"]["id"]
        except Exception:
            logging.exception("Pre-resolve by name failed; will attempt plain delete")

    try:
        # Удалить по id
        url_id = quote(str(label_id), safe='')
        r = await gmail_request(
            user_identifier = str(business_id),
            method = "DELETE",
            url = f"https://gmail.googleapis.com/gmail/v1/users/me/labels/{url_id}"
        )
        r.raise_for_status()
        if last_tools_used is not None:
            _register_tool_use(last_tools_used, {"id": f"delete_label_{int(time.time())}", "tool": "delete_label", "title": label_id, "text": label_id})
        return {"ok": True}
    except httpx.HTTPStatusError as e:
        body_text = ""
        try:
            body_text = e.response.text
        except Exception:
            body_text = str(e)
        try:
            if e.response.status_code == 404 or (e.response.status_code == 400 and "Invalid delete request" in (body_text or "")):
                try:
                    found = await label_name_to_id(business_id, label_id)
                except Exception:
                    found = {"ok": False}

                if not found.get("ok"):
                    status_code = e.response.status_code if getattr(e, "response", None) is not None else None
                    body = e.response.text if getattr(e, "response", None) is not None else str(e)
                    return {"ok": False, "error": "delete_label_failed", "status": status_code, "body": body}

                real_label = found.get("label")
                real_id = real_label.get("id")
                try:
                    url_real = quote(str(real_id), safe='')
                    r2 = await gmail_request(
                        user_identifier = str(business_id),
                        method = "DELETE",
                        url = f"https://gmail.googleapis.com/gmail/v1/users/me/labels/{url_real}"
                    )
                    r2.raise_for_status()
                    if last_tools_used is not None:
                        _register_tool_use(last_tools_used, {"id": f"delete_label_{int(time.time())}", "tool": "delete_label", "title": real_id, "text": f"resolved_from_name={label_id}"})
                    return {"ok": True, "deleted": {"id": real_id, "name": real_label.get("name")}}
                except httpx.HTTPStatusError as e2:
                    return {"ok": False, "error": "delete_label_failed", "status": e2.response.status_code, "body": e2.response.text}
        except Exception:
            logging.exception("Error handling HTTPStatusError in delete_label")
            return {"ok": False, "error": "delete_label_failed", "status": e.response.status_code if getattr(e, 'response', None) else None, "body": str(e)}
        return {"ok": False, "error": "delete_label_failed", "status": e.response.status_code, "body": e.response.text}
    except Exception as e:
        return {"ok": False, "error": "unexpected", "detail": str(e)}


async def batch_delete_labels_by_name(
    business_id: str,
    names: List[str],
    last_tools_used: Optional[list] = None
) -> dict:
    """Удаляет ярлыки по их именам (names).
    Ищет соответствие среди list_labels (case-insensitive exact match).
    Возвращает отчет: { ok: True, deleted: [{id,name}], not_found: [name], errors: [{name,id,status,body}] }
    """
    if not names:
        return {"ok": False, "error": "no_names_provided"}

    # Получаем существующие ярлыки
    labels_res = await list_labels(business_id)
    if not labels_res.get("ok"):
        return {"ok": False, "error": "list_labels_failed", "detail": labels_res}

    existing = labels_res.get("labels", []) or []
    name_map = { (l.get("name") or "").lower(): l for l in existing }

    deleted = []
    not_found = []
    errors = []

    for raw_name in names:
        if not raw_name:
            continue
        name = raw_name.strip()
        key = name.lower()
        label = name_map.get(key)
        if not label:
            matches = [l for n, l in name_map.items() if n.startswith(key) or key.startswith(n)]
            if len(matches) == 1:
                label = matches[0]
            elif len(matches) > 1:
                not_found.append(name)
                continue
            else:
                not_found.append(name)
                continue

        lid = label.get("id")
        try:
            url_id = quote(str(lid), safe='')
            r = await gmail_request(
                user_identifier = str(business_id), 
                method = "DELETE",
                url = f"https://gmail.googleapis.com/gmail/v1/users/me/labels/{url_id}"
            )
            if r.status_code in (200, 204):
                deleted.append({"id": lid, "name": label.get("name")})
            else:
                errors.append({"name": name, "id": lid, "status": r.status_code, "body": r.text})
        except Exception as e:
            errors.append({"name": name, "id": lid, "error": str(e)})

    if last_tools_used is not None:
        _register_tool_use(last_tools_used, {"id": f"batch_delete_labels_{int(time.time())}", "tool": "batch_delete_labels_by_name", "title": f"batch_delete_labels {len(names)}", "text": f"deleted={len(deleted)} not_found={len(not_found)} errors={len(errors)}"})

    return {"ok": True, "deleted": deleted, "not_found": not_found, "errors": errors}

# Пометить прочитанным/непрочитанным
async def set_message_read_state(business_id: str, message_id: str, read: bool = True, last_tools_used: Optional[list] = None):
    body = {"removeLabelIds": ["UNREAD"]} if read else {"addLabelIds": ["UNREAD"]}
    try:
        r = await gmail_request(user_identifier=str(business_id), method="POST",
                                url=f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{message_id}/modify",
                                json=body)
        r.raise_for_status()
        if last_tools_used is not None:
            _register_tool_use(last_tools_used, {"id": f"set_read_{int(time.time())}", "tool": "set_message_read_state", "title": message_id, "text": f"read={read}"})
        return {"ok": True}
    except httpx.HTTPStatusError as e:
        return {"ok": False, "error": "set_read_failed", "status": e.response.status_code, "body": e.response.text}
    except Exception as e:
        return {"ok": False, "error": "unexpected", "detail": str(e)}


# Архивировать (убрать INBOX)
async def archive_message(business_id: str, message_id: str, last_tools_used: Optional[list] = None):
    return await modify_message_labels(business_id, message_id, remove_label_ids=["INBOX"], last_tools_used=last_tools_used)


# Работа с тредами
async def list_threads(business_id: str, q: Optional[str] = None, max_results: int = 50, last_tools_used: Optional[list] = None):
    params = {"maxResults": max_results}
    if q: params["q"] = q
    try:
        r = await gmail_request(user_identifier=str(business_id), method="GET", url="https://gmail.googleapis.com/gmail/v1/users/me/threads", params=params)
        r.raise_for_status()
        j = r.json()
        threads = j.get("threads", [])
        if last_tools_used is not None:
            _register_tool_use(last_tools_used, {"id": f"list_threads_{int(time.time())}", "tool": "list_threads", "title": "threads", "text": f"count={len(threads)}"})
        return {"ok": True, "threads": threads}
    except Exception as e:
        return {"ok": False, "error": "list_threads_failed", "detail": str(e)}


async def get_thread(business_id: str, thread_id: str, format: str = "full", last_tools_used: Optional[list] = None):
    try:
        r = await gmail_request(user_identifier=str(business_id), method="GET", url=f"https://gmail.googleapis.com/gmail/v1/users/me/threads/{thread_id}", params={"format": format})
        r.raise_for_status()
        j = r.json()
        if last_tools_used is not None:
            _register_tool_use(last_tools_used, {"id": f"get_thread_{int(time.time())}", "tool": "get_thread", "title": thread_id, "text": thread_id})
        return {"ok": True, "thread": j}
    except Exception as e:
        return {"ok": False, "error": "get_thread_failed", "detail": str(e)}


# Черновики: создать и отправить
async def create_draft(business_id: str, to: str, subject: str, body: str, html: bool = False, last_tools_used: Optional[list] = None):
    msg = MIMEText(body, 'html' if html else 'plain', 'utf-8')
    msg['To'] = to
    msg['Subject'] = subject
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    try:
        r = await gmail_request(user_identifier=str(business_id), method="POST", url="https://gmail.googleapis.com/gmail/v1/users/me/drafts", json={"message": {"raw": raw}})
        r.raise_for_status()
        j = r.json()
        if last_tools_used is not None:
            _register_tool_use(last_tools_used, {"id": f"create_draft_{int(time.time())}", "tool": "create_draft", "title": subject, "text": to})
        return {"ok": True, "draft": j}
    except Exception as e:
        return {"ok": False, "error": "create_draft_failed", "detail": str(e)}

async def send_draft(business_id: str, draft_id: str, last_tools_used: Optional[list] = None):
    try:
        r = await gmail_request(user_identifier=str(business_id), method="POST", url=f"https://gmail.googleapis.com/gmail/v1/users/me/drafts/{draft_id}/send")
        r.raise_for_status()
        j = r.json()
        if last_tools_used is not None:
            _register_tool_use(last_tools_used, {"id": f"send_draft_{int(time.time())}", "tool": "send_draft", "title": draft_id, "text": draft_id})
        return {"ok": True, "message": j}
    except Exception as e:
        return {"ok": False, "error": "send_draft_failed", "detail": str(e)}


# Получить вложение (возвращает base64)
async def get_attachment(business_id: str, message_id: str, attachment_id: str, last_tools_used: Optional[list] = None):
    try:
        r = await gmail_request(user_identifier=str(business_id), method="GET", url=f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{message_id}/attachments/{attachment_id}")
        r.raise_for_status()
        j = r.json()
        data = j.get("data")
        if not data:
            return {"ok": False, "error": "no_attachment_data"}
        if last_tools_used is not None:
            _register_tool_use(last_tools_used, {"id": f"get_attachment_{int(time.time())}", "tool": "get_attachment", "title": attachment_id, "text": message_id})
        return {"ok": True, "data_base64url": data}
    except Exception as e:
        return {"ok": False, "error": "get_attachment_failed", "detail": str(e)}











# Watch / stop watch (Push notifications, требует GCP Pub/Sub topic настроенного в Google Cloud)
async def watch_mailbox(business_id: str, topic_name: str, label_ids: Optional[List[str]] = None, last_tools_used: Optional[list] = None):
    body = {"topicName": topic_name}
    if label_ids:
        body["labelIds"] = label_ids
    try:
        r = await gmail_request(user_identifier=str(business_id), method="POST", url="https://gmail.googleapis.com/gmail/v1/users/me/watch", json=body)
        r.raise_for_status()
        j = r.json()
        return {"ok": True, "watch": j}
    except Exception as e:
        return {"ok": False, "error": "watch_failed", "detail": str(e)}

async def stop_watch(business_id: str):
    try:
        r = await gmail_request(user_identifier=str(business_id), method="POST", url="https://gmail.googleapis.com/gmail/v1/users/me/stop")
        r.raise_for_status()
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": "stop_watch_failed", "detail": str(e)}


# Утилита: найти id ярлыка по имени
async def label_name_to_id(business_id: str, name: str):
    res = await list_labels(business_id)
    if not res.get("ok"):
        return res
    for l in res.get("labels", []):
        if (l.get("name") or "").lower() == (name or "").lower():
            return {"ok": True, "label": l}
    return {"ok": False, "error": "not_found"}
