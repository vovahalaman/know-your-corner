"""Streamlit chat frontend for Know Your Corner."""

import base64
import uuid

import pydeck as pdk
import streamlit as st

from know_your_corner import agent, contract, db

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
    st.session_state.pdf = None  # a contract waiting for the user's permission
    st.session_state.pdf_question = None  # text typed together with the PDF, answered once it's read
    st.session_state.contract = None  # what Gemini read from the contract, for the analyse_contract tool
    st.session_state.next_prompt = None  # sent to the agent on the next run, as if the user typed it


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


STEPS = {  # what the student sees while a tool runs
    "find_campus": "🎓 Finding your campus…",
    "list_neighborhoods": "🏘️ Looking through neighborhoods…",
    "get_neighborhood": "🏘️ Reading about the neighborhood…",
    "direct_routes": "🚇 Checking commute times…",
    "compare_neighborhoods": "📊 Comparing neighborhoods…",
    "list_residences": "🏠 Looking up student residences…",
    "get_living_costs": "💶 Checking living costs…",
    "get_safety_info": "🛡️ Checking safety information…",
    "save_to_shortlist": "⭐ Saving to your shortlist…",
    "get_shortlist": "⭐ Opening your shortlist…",
    "remove_from_shortlist": "⭐ Updating your shortlist…",
    "update_profile": "📝 Remembering that…",
    "forget_profile": "📝 Updating what I remember…",
    "analyse_contract": "⚖️ Checking your contract against the law…",
    "get_contract_clauses": "📄 Looking through your contract…",
}


REPORT_GONE = "The full report isn't saved. Add the PDF again to see it."


class Live:
    """Inside an assistant bubble: a status line while the agent works, then the answer as it arrives."""

    def __init__(self) -> None:
        self.box = st.empty()
        self.status = self.box.status("💭 Thinking…")
        self.place = st.empty()

    def on_tool(self, name: str) -> None:
        self.status.update(label=STEPS.get(name, "🔍 Looking things up…"))

    def on_text(self, text: str) -> None:
        self.box.empty()
        self.place.markdown(text + "▌")


def _pin(color: str, path: str) -> dict:
    """A round pin with a white Material icon (Apache 2.0) inside, as an inline SVG: nothing loaded from elsewhere."""
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" viewBox="0 0 24 24">'
           f'<circle cx="12" cy="12" r="11" fill="{color}" stroke="white" stroke-width="1.5"/>'
           f'<path transform="translate(5 5) scale(0.583)" fill="white" d="{path}"/></svg>')
    return {"url": "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode(), "width": 96, "height": 96}


PINS = {
    "neighborhood": _pin("#d64045", "M10 20v-6h4v6h5v-8h3L12 3 2 12h3v8z"),  # house
    "campus": _pin("#215291", "M5 13.18v4L12 21l7-3.82v-4L12 17l-7-3.82zM12 3 1 9l11 6 9-4.91V17h2V9L12 3z"),  # cap
}


def draw_map(places: list[dict], key: str) -> None:
    rows = [p | {"icon": PINS[p["kind"]]} for p in places]
    st.pydeck_chart(pdk.Deck(
        layers=[pdk.Layer("IconLayer", rows, get_icon="icon", get_position="[lon, lat]", get_size=34, pickable=True)],
        initial_view_state=pdk.ViewState(latitude=sum(p["lat"] for p in places) / len(places),
                                         longitude=sum(p["lon"] for p in places) / len(places), zoom=11),
        tooltip={"text": "{name}"},
    ), height=320, key=key, alt="Map of " + ", ".join(p["name"] for p in places))


def finish(prompt: str, turn: agent.Turn, live: Live) -> None:
    live.box.empty()
    if turn.pending:
        st.session_state.pending = (prompt, turn)
        st.rerun()
    live.place.markdown(turn.text)  # replaces the streamed text, or a partial one when the turn failed
    st.session_state.interaction_id = turn.interaction_id
    st.session_state.messages.append({"role": "assistant", "content": turn.text, "places": list(turn.places)})
    if turn.report:
        st.session_state.messages[-1]["report"] = contract.report(st.session_state.contract)
        st.markdown(st.session_state.messages[-1]["report"])
    if turn.places:
        draw_map(st.session_state.messages[-1]["places"], key=f"map-{len(st.session_state.messages) - 1}")
    if user_id and turn.ok:
        try:
            db.save_turn(user_id, st.session_state.chat_id, prompt, turn.text, turn.places, bool(turn.report))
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

for i, msg in enumerate(st.session_state.messages):
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] == "assistant":
            st.empty()  # same slot as Live's status line; otherwise the old text stays visible, greyed out
        if msg.get("report"):
            st.markdown(msg["report"])
        elif msg.get("checked_contract"):
            st.caption(REPORT_GONE]
        if msg.get("places"):
            draw_map(msg["places"], key=f"map-{i}")

if st.session_state.pending:
    prompt, turn = st.session_state.pending
    with st.chat_message("assistant"):
        st.markdown(turn.text)
        yes = st.button("Yes", type="primary")
        no = st.button("No")
        if yes or no:
            st.session_state.pending = None
            live = Live()
            turn = agent.confirm(turn.pending, approved=yes, user_id=user_id, contract=st.session_state.contract,
                                 on_tool=live.on_tool, on_text=live.on_text)
            finish(prompt, turn, live)
            st.rerun()  # finish() doesn't when the turn failed: drop the buttons

submitted = st.chat_input(
    "Ask me about living in Lisbon...", disabled=bool(st.session_state.pending),
    accept_file=True, file_type="pdf", max_upload_size=10,  # MB
)
prompt = None
if submitted and submitted.files:
    pdf = submitted.files[0]
    if pdf.getvalue().startswith(b"%PDF-"):  # the extension alone proves nothing
        st.session_state.messages.append({"role": "user", "content": f"📎 {pdf.name}", "contract": True})
        st.session_state.pdf = pdf.getvalue()
        st.session_state.pdf_question = submitted.text or None
        st.rerun()  # show the file in the chat
    st.error("That file isn't a valid PDF.")
elif submitted:
    prompt = submitted.text
elif st.session_state.next_prompt:
    prompt, st.session_state.next_prompt = st.session_state.next_prompt, None

if prompt:
    with st.chat_message("user"):
        st.markdown(prompt)
    history = [] if st.session_state.interaction_id else [m for m in st.session_state.messages if not m.get("contract")]
    st.session_state.messages.append({"role": "user", "content": prompt})

    with st.chat_message("assistant"):
        live = Live()
        turn = agent.handle(
            prompt, st.session_state.interaction_id, history=history, user_id=user_id,
            session_id=st.session_state.chat_id, contract=st.session_state.contract,
            on_tool=live.on_tool, on_text=live.on_text,
        )
        finish(prompt, turn, live)

if st.session_state.pdf:
    with st.chat_message("assistant"):
        st.markdown(
            "To read your contract, I need to send it to Google Gemini. It may contain names, ID numbers and "
            "addresses, so black those out first if you can. Know Your Corner won't save the file. The results "
            "(rent, dates, any problems and a short summary of each clause, without names) stay in this chat "
            "for your questions. Continue?"
        )
        yes = st.button("Yes, read it", type="primary")
        no = st.button("No, remove it")
        if yes or no:
            pdf, st.session_state.pdf = st.session_state.pdf, None
            if no:
                st.session_state.pdf_question = None
                st.rerun()
            question, st.session_state.pdf_question = st.session_state.pdf_question, None
            with st.status("📄 Reading your contract…") as status:
                result = contract.read(pdf, session_id=st.session_state.chat_id)
                status.update(label="✅ Contract read" if result else "⚠️ Couldn't read it", state="complete" if result else "error")
            st.session_state.contract = None  # a new file replaces the old one, even if it can't be read
            if result is None:
                st.error("I couldn't read that contract. Please try again.")
            elif not result.is_rental_contract:
                st.warning("That doesn't look like a rental contract.")
            else:
                st.session_state.contract = result
                st.session_state.next_prompt = question or "Check my contract."
                st.rerun()  # drop the consent message, then ask the agent like a typed message
