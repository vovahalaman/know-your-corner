"""Streamlit chat frontend for Know Your Corner."""

import uuid

import streamlit as st

from know_your_corner import agent, db

st.set_page_config(page_title="Know Your Corner", layout="centered")
st.title("Know Your Corner")
st.caption("Your AI guide to finding the perfect neighborhood in Lisbon")
st.caption("Journey times: [Transitous](https://transitous.org/sources/) · map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)")

user_id = st.user.get("sub") if st.user.get("is_logged_in") else None  # None: guest, nothing is saved


def show_chat(chat_id: str, messages: list[dict[str, str]]) -> None:
    st.session_state.chat_id = chat_id
    st.session_state.messages = messages
    # Gemini forgets old conversations, so a reopened chat starts a new one and sends its history as text.
    st.session_state.interaction_id = None
    st.session_state.pending = None  # (prompt, turn) while waiting for a yes or no


def new_chat() -> None:
    show_chat(str(uuid.uuid4()), [])


def open_chat(chat_id: str) -> None:
    try:
        show_chat(chat_id, db.load_chat(user_id, chat_id))
    except db.Error:
        st.error("Couldn't load that chat. Please try again.")


def delete_chat(chat_id: str) -> None:
    try:
        db.delete_chat(user_id, chat_id)
    except db.Error:
        st.error("Couldn't delete that chat. Please try again.")
        return
    if chat_id == st.session_state.chat_id:
        new_chat()
    st.rerun()  # close the dialog


@st.dialog("Delete chat?")
def confirm_delete(chat: dict[str, str]) -> None:
    st.text(f"“{chat['title']}” will be deleted. This can't be undone.")
    with st.container(horizontal=True, horizontal_alignment="right"):
        if st.button("Cancel"):
            st.rerun()
        delete = st.button("Delete", key=f"delete-{chat['_id']}", type="primary")
    if delete:
        delete_chat(chat["_id"])


def finish(prompt: str, turn: agent.Turn) -> None:
    if turn.pending:
        st.session_state.pending = (prompt, turn)
        st.rerun()
    st.markdown(turn.text)
    st.session_state.interaction_id = turn.interaction_id
    st.session_state.messages.append({"role": "assistant", "content": turn.text})
    if user_id and turn.ok:
        try:
            db.save_turn(user_id, st.session_state.chat_id, prompt, turn.text)
        except db.Error:
            st.warning("Couldn't save this message to your chat history.")
        else:
            st.rerun()  # show the chat in the sidebar


if "messages" not in st.session_state:
    new_chat()

with st.sidebar:
    if st.user.get("is_logged_in"):  # .get: the field is missing when auth isn't configured
        st.text(f"Logged in as {st.user.get('name') or st.user.get('email')}")
        st.button("Log out", on_click=st.logout)
        st.button("New chat", on_click=new_chat)
        st.caption("Your chats, shortlist, campus, budget and lifestyle are saved to your account.")
        try:
            for chat in db.list_chats(user_id):
                title, menu = st.columns([5, 1], vertical_alignment="center")
                title.button(chat["title"], key=chat["_id"], on_click=open_chat, args=(chat["_id"],), type="tertiary")
                if menu.menu_button(
                    # the dots must be the label: with icon=, Streamlit adds an arrow
                    ":material/more_horiz:", [":material/delete: Delete"], key=f"menu-{chat['_id']}",
                    help="Chat options", type="tertiary",
                ):
                    confirm_delete(chat)
        except db.Error:
            st.warning("Couldn't load your past chats.")
    else:
        st.button("Log in with Google", on_click=st.login)

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if st.session_state.pending:
    prompt, turn = st.session_state.pending
    with st.chat_message("assistant"):
        st.markdown(turn.text)
        yes = st.button("Yes", type="primary")
        no = st.button("No")
        if yes or no:
            st.session_state.pending = None
            with st.spinner("Thinking..."):
                turn = agent.confirm(turn.pending, approved=yes, user_id=user_id)
            finish(prompt, turn)
            st.rerun()  # finish() doesn't when the turn failed: drop the buttons

if prompt := st.chat_input("Ask me about living in Lisbon...", disabled=bool(st.session_state.pending)):
    with st.chat_message("user"):
        st.markdown(prompt)
    history = [] if st.session_state.interaction_id else list(st.session_state.messages)
    st.session_state.messages.append({"role": "user", "content": prompt})

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            turn = agent.handle(
                prompt, st.session_state.interaction_id,
                history=history, user_id=user_id, session_id=st.session_state.chat_id,
            )
        finish(prompt, turn)
