import json, requests
import streamlit as st

st.set_page_config(page_title="Micro X Voice Agent", page_icon="🎙️", layout="wide")
st.markdown("""<style>
.stApp{background:radial-gradient(1000px 600px at 85% -10%,#16265a,#0a112e 60%);color:#fff}
h1,h2,h3,p,li{color:#fff!important}
.hero{text-align:center;padding:28px 0 8px}
.hero .logo{font-size:64px}
.hero h1{font-size:52px;margin:0;letter-spacing:2px}
.hero p{color:#14c8b4!important;font-size:20px}
.card{background:#162652;border-top:5px solid #14c8b4;border-radius:16px;padding:22px;min-height:150px}
.card h3{margin-top:0}.card p{color:#d9e6f5!important}
.gold{color:#e8c56a}
</style>""", unsafe_allow_html=True)

st.markdown("""<div class="hero"><div class="logo">🎙️</div>
<h1>MICRO X VOICE AGENT</h1>
<p>Speak — your PC does the work. Powered by DeepSeek V4.1 Flash.</p></div>""", unsafe_allow_html=True)

c1,c2,c3 = st.columns(3)
for col,title,body in [
 (c1,"🗣️ Voice Commands","Speak in English or Urdu — the agent understands and acts on your PC."),
 (c2,"🧠 AI Brain","DeepSeek V4.1 Flash breaks every command into steps and builds a plan."),
 (c3,"🖥️ PC Control","Open apps, files, typing, clicks — it even sees the screen and presses buttons.")]:
    col.markdown(f'<div class="card"><h3>{title}</h3><p>{body}</p></div>', unsafe_allow_html=True)

st.divider()
st.subheader("🧪 Test the Agent")
st.caption("Type a command — the agent shows exactly what it will do on your PC. For real PC control, run the agent on your laptop below.")

api_key = st.secrets.get("OPENROUTER_API_KEY","") if hasattr(st,"secrets") else ""
if not api_key:
    api_key = st.text_input("OpenRouter API Key (free)", type="password",
        help="Sign in with Google at openrouter.ai and create a free key")

SYSTEM = """You control a Windows PC. Reply ONLY with a JSON list of steps:
[{"action":"...","arg":"..."}]
Actions: open_android_studio, open_project, open_code_folder, run_app,
open_presentation, open_live_app, open_app, open_url, search_google,
open_file, open_folder, type_text, press_enter, press_tab, hotkey,
scroll_down, scroll_up, click_at, look_at_screen, wait, speak.
End with a speak step confirming in English."""

cmd = st.chat_input("Example: Open Android Studio and run the project")
if cmd:
    st.chat_message("user").write(cmd)
    if not api_key:
        st.chat_message("assistant").write("Please add your free OpenRouter API key above first.")
    else:
        with st.spinner("DeepSeek V4.1 Flash is thinking..."):
            try:
                r = requests.post("https://openrouter.ai/api/v1/chat/completions",
                    headers={"Authorization":f"Bearer {api_key}"},
                    json={"model":"deepseek/deepseek-v4.1-flash-1214:free","temperature":0,
                          "messages":[{"role":"system","content":SYSTEM},
                                      {"role":"user","content":cmd}]}, timeout=90)
                r.raise_for_status()
                text = r.json()["choices"][0]["message"]["content"]
                steps = json.loads(text[text.find("["):text.rfind("]")+1])
                with st.chat_message("assistant"):
                    st.write("**My plan:**")
                    for i,s in enumerate(steps,1):
                        st.write(f"{i}. `{s.get('action')}` {s.get('arg','')}")
            except Exception as e:
                st.chat_message("assistant").write(f"Error: {e}")

st.divider()
st.subheader("💻 Run it on your PC")
st.code("""git clone https://github.com/aliraza0908/voice-pc-agent.git
cd voice-pc-agent
START.bat   <- just double-click this, paste your key the first time""", language="bash")
st.caption("Micro X — AI integrations, chatbots, automations. WhatsApp: +92 307 1914273")
