"""Streamlit chat frontend for Know Your Corner."""

import uuid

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
    st.session_state.pdf_question = None  # text typed together with the PDF, answered after the report
    st.session_state.read = None  # what Gemini read, waiting for the user to correct it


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
    "list_residences": "🏠 Looking up student residences…",
    "get_living_costs": "💶 Checking living costs…",
    "get_safety_info": "🛡️ Checking safety information…",
    "save_to_shortlist": "⭐ Saving to your shortlist…",
    "get_shortlist": "⭐ Opening your shortlist…",
    "remove_from_shortlist": "⭐ Updating your shortlist…",
    "update_profile": "📝 Remembering that…",
    "forget_profile": "📝 Updating what I remember…",
}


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


def finish(prompt: str, turn: agent.Turn, live: Live) -> None:
    live.box.empty()
    if turn.pending:
        st.session_state.pending = (prompt, turn)
        st.rerun()
    live.place.markdown(turn.text)  # replaces the streamed text, or a partial one when the turn failed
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

def latest_report() -> str | None:
    """The report of this chat's contract check. Messages marked "contract" are never saved or sent as history."""
    return next((m["content"] for m in reversed(st.session_state.messages)
                 if m.get("contract") and m["role"] == "assistant"), None)


def correct(read: contract.Contract) -> None:
    """Let the user fix what Gemini read, so a misread number can't cause a wrong warning."""
    st.markdown("**Is this what your contract says?** Correct anything I misread; leave a field empty if it isn't stated.")
    with st.form("contract-facts"):
        euros = dict(min_value=0.0, step=10.0, format="%.2f")
        read = read.model_copy(update={  # a negative value from the PDF would crash number_input
            k: max(v, 0) for k, v in read.model_dump().items() if isinstance(v, int | float) and not isinstance(v, bool)
        })
        days = dict(min_value=0, step=1)
        rent = st.number_input("Monthly rent (€)", value=read.monthly_rent, **euros)
        deposit = st.number_input("Deposit (€)", value=read.deposit, **euros)
        advance = st.number_input("Months of rent paid in advance", value=read.advance_rent_months, **days)
        start = st.date_input("Start date", value=contract.to_date(read.start_date), format="DD/MM/YYYY")
        end = st.date_input("End date", value=contract.to_date(read.end_date), format="DD/MM/YYYY")
        notice = st.number_input("Days of notice to leave early", value=read.tenant_notice_days, **days)
        late_fee = st.number_input("Late-payment fee (%)", value=read.late_fee_percent, min_value=0.0, step=1.0)
        with st.expander("More details"):
            grace = st.number_input("Days of delay before the late fee applies", value=read.late_fee_grace_days, **days)
            min_stay = st.number_input("Months before you're allowed to leave", value=read.tenant_min_stay_months, **days)
            your_renewal = st.number_input("Your notice to stop renewal (days)", value=read.tenant_nonrenewal_notice_days, **days)
            their_renewal = st.number_input("Landlord's notice to stop renewal (days)",
                                            value=read.landlord_nonrenewal_notice_days, **days)
            increase = st.number_input("Yearly rent increase (%)", value=read.rent_increase_percent_per_year,
                                       min_value=0.0, step=0.5)
            yes_no = {None: "Not stated", True: "Yes", False: "No"}
            owner = st.radio("Is the landlord the owner?", list(yes_no), format_func=yes_no.get,
                             index=list(yes_no).index(read.landlord_is_owner), horizontal=True)
            permission = st.radio("Owner's written permission to sublet?", list(yes_no), format_func=yes_no.get,
                                  index=list(yes_no).index(read.sublet_written_authorization), horizontal=True)
        if not st.form_submit_button("Check my contract", type="primary"):
            return
    st.status("⚖️ Checking it against the law…")
    fixed = read.model_copy(update={
        "monthly_rent": rent, "deposit": deposit, "advance_rent_months": advance, "tenant_notice_days": notice,
        "late_fee_percent": late_fee, "start_date": start and start.isoformat(), "end_date": end and end.isoformat(),
        "late_fee_grace_days": grace, "tenant_min_stay_months": min_stay, "tenant_nonrenewal_notice_days": your_renewal,
        "landlord_nonrenewal_notice_days": their_renewal, "rent_increase_percent_per_year": increase,
        "landlord_is_owner": owner, "sublet_written_authorization": permission,
    })
    st.session_state.messages.append({"role": "assistant", "content": contract.report(fixed), "contract": True})
    st.session_state.read = None
    st.rerun()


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
            live = Live()
            turn = agent.confirm(turn.pending, approved=yes, user_id=user_id, on_tool=live.on_tool, on_text=live.on_text)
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
        st.session_state.read = None
        st.rerun()  # show the file in the chat
    st.error("That file isn't a valid PDF.")
elif submitted:
    prompt = submitted.text
elif st.session_state.pdf_question and latest_report() and not (st.session_state.pdf or st.session_state.read):
    prompt, st.session_state.pdf_question = st.session_state.pdf_question, None

if prompt:
    with st.chat_message("user"):
        st.markdown(prompt)
    history = [] if st.session_state.interaction_id else [m for m in st.session_state.messages if not m.get("contract")]
    st.session_state.messages.append({"role": "user", "content": prompt})

    with st.chat_message("assistant"):
        live = Live()
        turn = agent.handle(
            prompt, st.session_state.interaction_id, history=history, user_id=user_id,
            session_id=st.session_state.chat_id, contract=latest_report(),
            on_tool=live.on_tool, on_text=live.on_text,
        )
        finish(prompt, turn, live)

if st.session_state.pdf:
    with st.chat_message("assistant"):
        st.markdown(
            "To read your contract, I need to send it to Google Gemini. It may contain names, ID numbers and "
            "addresses, so black those out first if you can. Know Your Corner won't save the file. The results "
            "(rent, dates and any problems, without names) stay in this chat for your questions. Continue?"
        )
        yes = st.button("Yes, read it", type="primary")
        no = st.button("No, remove it")
        if yes or no:
            pdf, st.session_state.pdf = st.session_state.pdf, None
            if no:
                st.session_state.pdf_question = None
                st.rerun()
            with st.status("📄 Reading your contract…") as status:
                result = contract.read(pdf)
                status.update(label="✅ Contract read" if result else "⚠️ Couldn't read it", state="complete" if result else "error")
            if result is None:
                st.error("I couldn't read that contract. Please try again.")
            elif not result.is_rental_contract:
                st.warning("That doesn't look like a rental contract.")
            else:
                st.session_state.read = result
                st.rerun()
            st.session_state.pdf_question = None

if st.session_state.read:
    with st.chat_message("assistant"):
        correct(st.session_state.read)
