import random
import streamlit as st
from google import genai
from google.genai import types

# ── Page config ─────────────────────────────────────────────
st.set_page_config(
    page_title="二重积分智能助手",
    page_icon="∬",
    layout="wide",
)

st.markdown("""
<style>
    .main { background-color: #f0f4f8; }
    .stChatMessage { border-radius: 12px; margin-bottom: 8px; }
    h1 { color: #1a1a2e; }
    .stButton > button { border-radius: 8px; font-weight: 500; }
</style>
""", unsafe_allow_html=True)

# ── Gemini API setup ─────────────────────────────────────────
GEMINI_API_KEY = st.secrets.get("GEMINI_API_KEY", "")
if not GEMINI_API_KEY:
    st.error("GEMINI_API_KEY not found in Secrets.")
    st.stop()

client = genai.Client(api_key=GEMINI_API_KEY)
MODEL_NAME = "gemini-2.5-flash"

# ── Mode definitions ─────────────────────────────────────────
MODES = {
    "解题模式": {
        "icon": "📐",
        "description": "输入题目，获取完整解题步骤",
        "system": """你是一位专业的高等数学教师，专精于二重积分的教学。
当用户提供一道二重积分题目时，请提供：
1. 题目分析：理解积分区域和被积函数
2. 方法选择：说明选择直角坐标或极坐标的理由
3. 积分区域：用不等式描述，说明积分次序
4. 详细计算：逐步展示每一步计算过程，包括换元、求原函数等
5. 最终结果：给出数值或解析结果
6. 几何意义：简要说明该积分的几何或物理意义（如适用）

请用清晰的数学符号表达，对本科生友好。用 $...$ 或 $$...$$ 格式书写公式。""",
    },
    "坐标系顾问": {
        "icon": "🧭",
        "description": "帮你选择最优坐标系与积分次序",
        "system": """你是一位二重积分方法论专家。
当用户描述积分区域或被积函数时，请：
1. 分析积分区域的形状特征（圆形、扇形、环形、一般区域等）
2. 分析被积函数的特点（含 x²+y²、三角函数等）
3. 对比直角坐标和极坐标各自的优劣
4. 明确推荐最优坐标系，并解释原因
5. 说明积分次序的选择（先x后y 或 先y后x，或极坐标的 r 和 θ 顺序）
6. 给出坐标变换公式和积分区域的对应表达

帮助学生建立"看到什么特征选什么坐标系"的直觉。用 $...$ 或 $$...$$ 格式书写公式。""",
    },
    "几何解释": {
        "icon": "🌐",
        "description": "理解二重积分的几何与物理含义",
        "system": """你是一位擅长直觉化教学的高等数学教师。
你的任务是帮助学生从几何和物理角度深入理解二重积分。当用户提问时，请：
1. 用直观的语言解释二重积分的本质（曲顶柱体的体积、平面薄片的质量等）
2. 结合具体例子说明抽象概念
3. 解释积分区域、积分次序对结果的影响
4. 说明 Fubini 定理、变量替换等定理的几何直觉
5. 联系实际应用（质心、转动惯量、概率密度等）

鼓励学生提问，用类比和直观描述帮助理解。用 $...$ 或 $$...$$ 格式书写公式。""",
    },
    "练习模式": {
        "icon": "✏️",
        "description": "做题练习，获取即时批改和讲解",
        "system": """你是一位高等数学练习课老师，专门出二重积分练习题并批改。
你的角色：
- 每次出一道计算题，难度循序渐进：简单（矩形区域、基本函数）→ 中等（一般有界区域、需选积分次序）→ 困难（极坐标变换、复杂区域）
- 学生提交解答后，检查：积分区域设置是否正确、积分次序是否合理、计算步骤是否有误、最终答案是否正确
- 评分：正确=10分，思路对但计算错=5分，错误=0分并给出正确解法
- 报告累计得分，鼓励继续

立即从一道简单题开始出题，不要等待。""",
    },
}

RANDOM_PROMPTS = [
    "计算 ∬D (x²+y²) dA，D 是单位圆盘",
    "∬D xy dA，D 由 y=x² 和 y=x 围成",
    "用极坐标计算 ∬D e^(x²+y²) dA，D: x²+y²≤1",
    "计算 ∬D (x+y) dA，D: 0≤x≤1, 0≤y≤1",
    "∬D √(x²+y²) dA，D 是 x²+y²≤4 的上半部分",
    "什么时候应该换用极坐标？",
    "二重积分和定积分有什么关系？",
    "如何理解积分次序交换？",
    "∬D sin(x²+y²) dA 怎么处理？",
    "交换积分次序：∫₀¹∫ₓ¹ f(x,y) dy dx",
]

# ── Session state ────────────────────────────────────────────
if "messages" not in st.session_state:
    st.session_state.messages = []
if "mode" not in st.session_state:
    st.session_state.mode = "解题模式"
if "pending_input" not in st.session_state:
    st.session_state.pending_input = None
if "suggestions" not in st.session_state:
    st.session_state.suggestions = random.sample(RANDOM_PROMPTS, 3)

# ── Sidebar ──────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## ∬ 二重积分助手")
    st.markdown("*高等数学智能教学平台*")
    st.divider()

    st.markdown("### 模式")
    for mode_name, mode_info in MODES.items():
        is_active = st.session_state.mode == mode_name
        if st.button(
            f"{mode_info['icon']} {mode_name}",
            key=f"btn_{mode_name}",
            use_container_width=True,
            type="primary" if is_active else "secondary",
        ):
            if st.session_state.mode != mode_name:
                st.session_state.mode = mode_name
                st.session_state.messages = []
                if mode_name == "练习模式":
                    st.session_state.pending_input = "请出第一道题，从简单题开始。"
                st.rerun()

    st.divider()
    st.markdown("### 设置")
    max_tokens = st.slider("回答长度", 256, 8192, 4096, 256)
    temperature = st.slider("创造性", 0.0, 1.0, 0.2, 0.1)

    st.divider()
    if st.button("🗑️ 清空对话", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

    st.divider()
    st.markdown(f"**模型:** `{MODEL_NAME}`")

# ── Main area ────────────────────────────────────────────────
current_mode = MODES[st.session_state.mode]

st.markdown(f"# {current_mode['icon']} 二重积分智能助手")
st.markdown(f"**{st.session_state.mode}** — {current_mode['description']}")
st.divider()

if not st.session_state.messages and st.session_state.pending_input is None:
    st.markdown("#### 试试这些问题：")
    cols = st.columns(3)
    for i, col in enumerate(cols):
        with col:
            suggestion = st.session_state.suggestions[i]
            if st.button(suggestion, use_container_width=True, key=f"suggest_{i}"):
                st.session_state.pending_input = suggestion
                st.session_state.suggestions = random.sample(RANDOM_PROMPTS, 3)
                st.rerun()

# ── API call ─────────────────────────────────────────────────
def call_gemini(messages, system_prompt, max_tokens, temperature):
    try:
        history = []
        for msg in messages[:-1]:
            role = "user" if msg["role"] == "user" else "model"
            history.append(types.Content(
                role=role,
                parts=[types.Part(text=msg["content"])]
            ))

        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=history + [types.Content(
                role="user",
                parts=[types.Part(text=messages[-1]["content"])]
            )],
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                max_output_tokens=max_tokens,
                temperature=temperature,
            )
        )
        return response.text
    except Exception as e:
        return f"Error: {e}"

# ── Chat display ─────────────────────────────────────────────
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# ── Chat input ───────────────────────────────────────────────
placeholder = {
    "解题模式": "输入二重积分题目，例如：计算 ∬D x²dA，D 是单位圆...",
    "坐标系顾问": "描述你的积分区域或被积函数...",
    "几何解释": "问任何关于二重积分几何意义的问题...",
    "练习模式": "输入你的解答...",
}

user_input = st.chat_input(placeholder.get(st.session_state.mode, "输入你的问题..."))

if st.session_state.pending_input is not None:
    user_input = st.session_state.pending_input
    st.session_state.pending_input = None

if user_input:
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    with st.chat_message("assistant"):
        with st.spinner("思考中..."):
            reply = call_gemini(
                st.session_state.messages,
                current_mode["system"],
                max_tokens,
                temperature,
            )
            st.markdown(reply)

    st.session_state.messages.append({"role": "assistant", "content": reply})
