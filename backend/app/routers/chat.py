"""Private messaging between farmers, local DFL suppliers, and officers."""
from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.errors import DuplicateKeyError

from app.models import (
    AccountRole,
    AuthSession,
    ChatMessage,
    ChatThread,
    Farmer,
    SericultureOfficer,
    UsernameCredential,
    WormSupplier,
)
from app.schemas.chat import (
    ChatContactOut,
    ChatMessageCreate,
    ChatMessageOut,
    ChatThreadCreate,
    ChatThreadOut,
)
from app.security import require_roles

router = APIRouter(prefix="/api/chat", tags=["Private messaging"])
CHAT_ROLES = (AccountRole.FARMER, AccountRole.WORM_SUPPLIER, AccountRole.SERICULTURE_OFFICER)
RECIPIENT_ROLES = (AccountRole.WORM_SUPPLIER, AccountRole.SERICULTURE_OFFICER)


def _thread_out(thread: ChatThread) -> ChatThreadOut:
    return ChatThreadOut(
        id=str(thread.id),
        farmer_id=thread.farmer_id,
        farmer_name=thread.farmer_name,
        farmer_username=thread.farmer_username,
        farmer_village=thread.farmer_village,
        recipient_role=thread.recipient_role,
        recipient_id=thread.recipient_id,
        recipient_name=thread.recipient_name,
        recipient_username=thread.recipient_username,
        updated_at=thread.updated_at,
    )


async def _farmer_for_session(session: AuthSession) -> Farmer:
    if session.profile_id is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Farmer session has no profile.")
    try:
        farmer = await Farmer.get(PydanticObjectId(session.profile_id))
    except (TypeError, ValueError):
        farmer = None
    if farmer is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Farmer profile no longer exists.")
    return farmer


async def _thread_for_participant(thread_id: str, session: AuthSession) -> ChatThread:
    try:
        thread = await ChatThread.get(PydanticObjectId(thread_id))
    except (TypeError, ValueError):
        thread = None
    if thread is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Chat thread not found.")
    if session.role == AccountRole.FARMER and thread.farmer_id == session.profile_id:
        return thread
    if thread.recipient_role == session.role and thread.recipient_id == session.profile_id:
        return thread
    raise HTTPException(status.HTTP_404_NOT_FOUND, "Chat thread not found.")


@router.get("/contacts", response_model=list[ChatContactOut])
async def chat_contacts(
    session: AuthSession = Depends(require_roles(AccountRole.FARMER)),
) -> list[ChatContactOut]:
    farmer = await _farmer_for_session(session)
    contacts: list[ChatContactOut] = []
    suppliers = await WormSupplier.find({"taluk_cluster": farmer.taluk_cluster}).sort("name").limit(100).to_list()
    for supplier in suppliers:
        credential = await UsernameCredential.find_one(
            {"role": AccountRole.WORM_SUPPLIER.value, "profile_id": str(supplier.id)}
        )
        if credential:
            contacts.append(
                ChatContactOut(
                    id=str(supplier.id),
                    role=AccountRole.WORM_SUPPLIER,
                    name=supplier.name,
                    username=credential.username,
                    location=supplier.village,
                )
            )
    officers = await SericultureOfficer.find(
        {"taluk_cluster": farmer.taluk_cluster, "is_active": True}
    ).sort("name").limit(100).to_list()
    for officer in officers:
        credential = await UsernameCredential.find_one(
            {"role": AccountRole.SERICULTURE_OFFICER.value, "profile_id": str(officer.id)}
        )
        if credential:
            contacts.append(
                ChatContactOut(
                    id=str(officer.id),
                    role=AccountRole.SERICULTURE_OFFICER,
                    name=officer.name,
                    username=credential.username,
                    location=officer.taluk_cluster,
                )
            )
    return contacts


@router.get("/threads", response_model=list[ChatThreadOut])
async def chat_threads(
    session: AuthSession = Depends(require_roles(*CHAT_ROLES)),
) -> list[ChatThreadOut]:
    if session.profile_id is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account has no profile.")
    query = (
        {"farmer_id": session.profile_id}
        if session.role == AccountRole.FARMER
        else {"recipient_role": session.role.value, "recipient_id": session.profile_id}
    )
    rows = await ChatThread.find(query).sort("-updated_at").to_list()
    return [_thread_out(thread) for thread in rows]


@router.post("/threads", response_model=ChatThreadOut, status_code=status.HTTP_201_CREATED)
async def open_chat_thread(
    payload: ChatThreadCreate,
    session: AuthSession = Depends(require_roles(AccountRole.FARMER)),
) -> ChatThreadOut:
    if payload.recipient_role not in RECIPIENT_ROLES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Choose a DFL supplier or Sericulture Officer.")
    farmer = await _farmer_for_session(session)
    farmer_credential = await UsernameCredential.find_one(
        {"role": AccountRole.FARMER.value, "profile_id": str(farmer.id)}
    )
    if farmer_credential is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Set up a username before starting a chat.")
    try:
        recipient_id = PydanticObjectId(payload.recipient_id)
        if payload.recipient_role == AccountRole.WORM_SUPPLIER:
            recipient = await WormSupplier.get(recipient_id)
            if recipient is None or recipient.taluk_cluster != farmer.taluk_cluster:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "Supplier not found in your taluk cluster.")
        else:
            recipient = await SericultureOfficer.get(recipient_id)
            if (
                recipient is None
                or not recipient.is_active
                or recipient.taluk_cluster != farmer.taluk_cluster
            ):
                raise HTTPException(status.HTTP_404_NOT_FOUND, "Officer not found in your taluk cluster.")
    except (TypeError, ValueError) as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Choose a valid chat contact.") from exc

    recipient_credential = await UsernameCredential.find_one(
        {"role": payload.recipient_role.value, "profile_id": str(recipient.id)}
    )
    if recipient_credential is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "This contact does not have a login account.")

    pair = {
        "farmer_id": str(farmer.id),
        "recipient_role": payload.recipient_role.value,
        "recipient_id": str(recipient.id),
    }
    existing = await ChatThread.find_one(pair)
    if existing is not None:
        return _thread_out(existing)

    thread = ChatThread(
        farmer_id=str(farmer.id),
        farmer_name=farmer.name,
        farmer_username=farmer_credential.username,
        farmer_village=farmer.village,
        taluk_cluster=farmer.taluk_cluster,
        recipient_role=payload.recipient_role,
        recipient_id=str(recipient.id),
        recipient_name=recipient.name,
        recipient_username=recipient_credential.username,
    )
    try:
        await thread.insert()
    except DuplicateKeyError:
        existing = await ChatThread.find_one(pair)
        if existing is None:
            raise
        thread = existing
    return _thread_out(thread)


@router.get("/threads/{thread_id}/messages", response_model=list[ChatMessageOut])
async def thread_messages(
    thread_id: str,
    session: AuthSession = Depends(require_roles(*CHAT_ROLES)),
) -> list[ChatMessageOut]:
    thread = await _thread_for_participant(thread_id, session)
    messages = await ChatMessage.find({"thread_id": str(thread.id)}).sort("created_at").limit(500).to_list()
    return [
        ChatMessageOut(
            id=str(message.id),
            thread_id=message.thread_id,
            sender_role=message.sender_role,
            sender_id=message.sender_id,
            sender_name=message.sender_name,
            body=message.body,
            created_at=message.created_at,
        )
        for message in messages
    ]


@router.post(
    "/threads/{thread_id}/messages",
    response_model=ChatMessageOut,
    status_code=status.HTTP_201_CREATED,
)
async def send_message(
    thread_id: str,
    payload: ChatMessageCreate,
    session: AuthSession = Depends(require_roles(*CHAT_ROLES)),
) -> ChatMessageOut:
    thread = await _thread_for_participant(thread_id, session)
    if session.profile_id is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account has no profile.")
    sender_name = thread.farmer_name if session.role == AccountRole.FARMER else thread.recipient_name
    message = ChatMessage(
        thread_id=str(thread.id),
        sender_role=session.role,
        sender_id=session.profile_id,
        sender_name=sender_name,
        body=payload.body.strip(),
    )
    if not message.body:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Message cannot be blank.")
    await message.insert()
    thread.updated_at = message.created_at
    await thread.save()
    return ChatMessageOut(
        id=str(message.id),
        thread_id=message.thread_id,
        sender_role=message.sender_role,
        sender_id=message.sender_id,
        sender_name=message.sender_name,
        body=message.body,
        created_at=message.created_at,
    )
