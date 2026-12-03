from __future__ import annotations

import base64
import csv
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import streamlit as st
import streamlit.components.v1 as components
from PIL import Image


APP_DIR = Path(__file__).resolve().parent
CONTROLS_COMPONENT = components.declare_component(
    "savemeal_cooking_controls",
    path=str(APP_DIR / "components" / "cooking_controls"),
)


@dataclass(frozen=True)
class Step:
    title: str
    seconds: int
    instruction: str
    microwave_seconds_700w: int | None = None
    microwave_seconds_1000w: int | None = None


@dataclass(frozen=True)
class Recipe:
    folder: str
    title: str
    total_minutes: int
    ingredients: tuple[str, ...]
    ingredient_tags: tuple[str, ...]
    steps: tuple[Step, ...]
    sources: tuple[str, ...]
    variant: str = "B"


DELIVERY_FEE = 3_000

CSV_FILES = {
    "menus": "세이브밀_메뉴별절감액,재료,설명 - 전체메뉴구성.csv",
    "ingredients": "세이브밀_메뉴별절감액,재료,설명 - 메뉴별 재료.csv",
    "steps": "세이브밀_메뉴별절감액,재료,설명 - 메뉴별 단계 설명.csv",
    "savings": "세이브밀_메뉴별절감액,재료,설명 - 메뉴별 절감액.csv",
}


def read_csv_rows(filename: str) -> list[dict[str, str]]:
    with (APP_DIR / filename).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def _integer(value: str) -> int:
    return int(value.replace(",", "").strip())


def load_catalog() -> tuple[tuple[Recipe, ...], tuple[Recipe, ...], dict[str, dict[str, int]]]:
    menu_rows = [
        row for row in read_csv_rows(CSV_FILES["menus"])
        if row.get("번호") and row.get("메뉴")
    ]
    ingredient_rows = read_csv_rows(CSV_FILES["ingredients"])
    step_rows = read_csv_rows(CSV_FILES["steps"])
    saving_rows = [
        row for row in read_csv_rows(CSV_FILES["savings"])
        if row.get("번호") and row.get("메뉴")
    ]

    ingredients: dict[str, list[str]] = {}
    current_menu = ""
    for row in ingredient_rows:
        current_menu = row.get("메뉴") or current_menu
        if not current_menu or not row.get("재료"):
            continue
        quantity = row["사용량"].strip()
        if quantity.endswith(".0"):
            quantity = quantity[:-2]
        ingredients.setdefault(current_menu, []).append(
            f'{row["재료"]} {quantity}{row["단위"]}'
        )

    steps_by_variant: dict[tuple[str, str], list[Step]] = {}
    current_menu = ""
    current_variant = "B"
    for row in step_rows:
        current_menu = row.get("메뉴") or current_menu
        variant_name = row.get("안", "").strip()
        if variant_name:
            current_variant = "A" if variant_name.startswith("A") else "B"
        if not current_menu or not row.get("단계"):
            continue
        seconds = _integer(row["단계별 소요시간(초)"])
        seconds_700w = row.get("단계별 소요시간(초)", "").strip() if current_variant == "A" else ""
        seconds_1000w = row.get("1000W 단계별 소요시간(초)", "").strip() if current_variant == "A" else ""
        steps_by_variant.setdefault((current_menu, current_variant), []).append(
            Step(
                title=row["단계명"],
                seconds=seconds,
                instruction=row["안내 문구(요리창 화면용)"],
                microwave_seconds_700w=_integer(seconds_700w) if seconds_700w else None,
                microwave_seconds_1000w=_integer(seconds_1000w) if seconds_1000w else None,
            )
        )

    savings_by_menu: dict[str, dict[str, int]] = {}
    sources_by_menu: dict[str, tuple[str, ...]] = {}
    for row in saving_rows:
        menu = row["메뉴"]
        savings_by_menu[menu] = {
            "ingredient_cost": _integer(row["1인분 재료비(원)"]),
            "delivery_price": _integer(row["배달 음식값(원)"]),
            "delivery_fee": DELIVERY_FEE,
            "delivery_total": _integer(row["배달 총액(원)"]),
            "savings": _integer(row["절감액(원)"]),
        }
        sources_by_menu[menu] = (
            f'비교 메뉴: {row["비교 메뉴"]}',
            f'가격 출처: {row["출처"]}',
        )

    recipes_by_variant: dict[str, list[Recipe]] = {"A": [], "B": []}
    for row in menu_rows:
        menu = row["메뉴"]
        tags = tuple(part.strip() for part in row["재료"].split(",") if part.strip())
        variants = ("B", "A") if row.get("A(전자레인지)") == "O" else ("B",)
        for variant in variants:
            recipe_steps = tuple(steps_by_variant.get((menu, variant), ()))
            if not recipe_steps:
                raise ValueError(f"{menu}의 {variant}안 단계 정보가 CSV에 없습니다.")
            if not (APP_DIR / menu).is_dir():
                raise FileNotFoundError(f"{menu} 메뉴 미디어 폴더를 찾을 수 없습니다.")
            duration_seconds = sum(
                (
                    step.microwave_seconds_700w
                    if variant == "A" and step.microwave_seconds_700w is not None
                    else step.seconds
                )
                for step in recipe_steps
            )
            recipes_by_variant[variant].append(
                Recipe(
                    folder=menu,
                    title=menu,
                    total_minutes=max(1, math.ceil(duration_seconds / 60)),
                    ingredients=tuple(ingredients.get(menu, ())),
                    ingredient_tags=tags,
                    steps=recipe_steps,
                    sources=sources_by_menu[menu],
                    variant=variant,
                )
            )

    for recipe in recipes_by_variant["A"]:
        if not (APP_DIR / recipe.folder / "A안_전자레인지").is_dir():
            raise FileNotFoundError(f"{recipe.title}의 A안 미디어 폴더를 찾을 수 없습니다.")
    return tuple(recipes_by_variant["B"]), tuple(recipes_by_variant["A"]), savings_by_menu


RECIPES, MICROWAVE_RECIPES, SAVINGS_BY_MENU = load_catalog()


def calculate_savings(menu_name: str) -> dict[str, int]:
    return SAVINGS_BY_MENU[menu_name]

THEME_PALETTES = {
    "Default": {
        "background": "#F4F5F7",
        "surface": "#FFFFFF",
        "text": "#1F2937",
        "muted": "#4B5563",
        "accent": "#475569",
        "accent_hover": "#334155",
        "button_text": "#FFFFFF",
        "soft": "#E5E7EB",
        "complete": "#CBD5E1",
        "border": "#D1D5DB",
        "scheme": "light",
    },
    "Black": {
        "background": "#09090B",
        "surface": "#18181B",
        "text": "#FFFFFF",
        "muted": "#E4E4E7",
        "accent": "#FBBF24",
        "accent_hover": "#F59E0B",
        "button_text": "#18181B",
        "soft": "#27272A",
        "complete": "#3F3F46",
        "border": "#52525B",
        "scheme": "dark",
    },
    "Cream": {
        "background": "#FFF7ED",
        "surface": "#FFFBEB",
        "text": "#292524",
        "muted": "#57534E",
        "accent": "#C2410C",
        "accent_hover": "#9A3412",
        "button_text": "#FFFFFF",
        "soft": "#FED7AA",
        "complete": "#FDBA74",
        "border": "#E7D5C2",
        "scheme": "light",
    },
    "Ocean": {
        "background": "#EFF6FF",
        "surface": "#FFFFFF",
        "text": "#0F172A",
        "muted": "#334155",
        "accent": "#2563EB",
        "accent_hover": "#1D4ED8",
        "button_text": "#FFFFFF",
        "soft": "#DBEAFE",
        "complete": "#BFDBFE",
        "border": "#BFDBFE",
        "scheme": "light",
    },
}


def theme_checkbox_key(name: str) -> str:
    return f"theme-choice-{name.lower()}"


def select_theme(name: str) -> None:
    selected = name if st.session_state[theme_checkbox_key(name)] else "Default"
    st.session_state.theme = selected
    for theme_name in THEME_PALETTES:
        st.session_state[theme_checkbox_key(theme_name)] = theme_name == selected


def select_kitchen_profile() -> None:
    st.session_state.kitchen_profile = st.session_state.kitchen_profile_selector


def select_microwave_wattage() -> None:
    st.session_state.microwave_wattage = st.session_state.microwave_wattage_selector


@st.cache_data(show_spinner=False)
def read_asset(path: str) -> bytes:
    return Path(path).read_bytes()


@st.cache_data(show_spinner=False)
def step_image_canvas(path: str) -> Image.Image:
    with Image.open(path) as source:
        image = source.convert("RGB")
    canvas_width = (image.height * 3 + 1) // 2
    canvas = Image.new("RGB", (canvas_width, image.height), "white")
    canvas.paste(image, ((canvas_width - image.width) // 2, 0))
    return canvas


def asset_path(recipe: Recipe, kind: str, step: int | None = None) -> Path:
    folder = APP_DIR / recipe.folder
    if recipe.variant == "A":
        folder = folder / "A안_전자레인지"
        if kind == "finished":
            return folder / f"{recipe.folder}_A_0_완성이미지.png"
        if kind == "infographic":
            return folder / f"{recipe.folder}_A_0_인포그래픽.png"
        if step is None:
            raise ValueError(f"A step number is required for {kind} assets.")
        if kind == "image":
            return folder / f"{recipe.folder}_A_{step}단계_이미지.png"
        if kind == "voice":
            return folder / f"{recipe.folder}_A_{step}단계_voice.mp3"
        raise ValueError(f"No {kind} asset is available for the microwave recipe.")
    if kind == "finished":
        return folder / f"{recipe.folder}_0_완성이미지.png"
    if kind == "infographic":
        return folder / f"{recipe.folder}_0_인포그래픽.png"
    if step is None:
        raise ValueError(f"A step number is required for {kind} assets.")
    suffix = "이미지.png" if kind == "image" else "voice.mp3"
    return folder / f"{recipe.folder}_{step}단계_{suffix}"


def recipes_for_profile() -> tuple[Recipe, ...]:
    return MICROWAVE_RECIPES if st.session_state.kitchen_profile == "A" else RECIPES


def selected_microwave_seconds(step: Step) -> int | None:
    if st.session_state.microwave_wattage == "700W":
        return step.microwave_seconds_700w
    if st.session_state.microwave_wattage == "1000W":
        return step.microwave_seconds_1000w
    return None


def format_duration(seconds: int) -> str:
    minutes, remaining_seconds = divmod(seconds, 60)
    if minutes and remaining_seconds:
        return f"{minutes}분 {remaining_seconds}초"
    if minutes:
        return f"{minutes}분"
    return f"{remaining_seconds}초"


def cooking_instruction(step: Step) -> str:
    return step.instruction


def go_to(phase: str) -> None:
    st.session_state.phase = phase


def render_home() -> None:
    st.markdown('<div class="eyebrow">맞춤 레시피 추천</div>', unsafe_allow_html=True)
    st.markdown('<h1 class="main-title">세이브밀</h1>', unsafe_allow_html=True)
    st.markdown(
        '<p class="sub-title">집에 있는 재료로 만드는 쉬운 한 끼</p>',
        unsafe_allow_html=True,
    )
    st.subheader("주방 환경을 선택해 주세요")
    st.radio(
        "조리 환경",
        options=("A", "B"),
        format_func=lambda value: (
            "자취생 초간단 열원 · 전자레인지 중심"
            if value == "A"
            else "일반 가정 · 가스레인지/인덕션 다구 열원"
        ),
        horizontal=False,
        key="kitchen_profile_selector",
        on_change=select_kitchen_profile,
        label_visibility="collapsed",
    )
    if st.session_state.kitchen_profile == "A":
        st.selectbox(
            "전자레인지 출력",
            options=("700W", "1000W", "모름"),
            key="microwave_wattage_selector",
            on_change=select_microwave_wattage,
            help="출력을 모르면 기기 뒷면이나 문 안쪽의 표시를 확인해 주세요. 모를 때는 1분부터 짧게 가열하고 20초씩 추가하며 상태를 확인합니다.",
        )
        st.caption("칼·도마·가스레인지 없이 주방가위와 전자레인지용 그릇으로 만드는 메뉴를 추천해요.")
    else:
        st.info("칼·도마·냄비·프라이팬을 사용하는 단계별 화력 조절 레시피를 보여드려요.")

    recipes_for_kitchen = recipes_for_profile()
    all_tags = sorted({tag for recipe in recipes_for_kitchen for tag in recipe.ingredient_tags})
    selected_tags = st.multiselect(
        "가지고 있는 재료를 선택해 주세요",
        all_tags,
        placeholder="예: 밥, 계란, 김치",
    )
    st.caption("재료가 많이 맞는 메뉴부터 추천해요. 재료를 고르지 않으면 전체 메뉴를 보여드려요.")

    recipes = sorted(
        recipes_for_kitchen,
        key=lambda item: (
            -len(set(selected_tags) & set(item.ingredient_tags)),
            item.title,
        ),
    )
    columns = st.columns(2)
    for index, recipe in enumerate(recipes):
        matching = len(set(selected_tags) & set(recipe.ingredient_tags))
        with columns[index % 2]:
            st.image(str(asset_path(recipe, "finished")), use_column_width=True)
            st.markdown(f"### {recipe.title}")
            st.caption(f"1인분 · 약 {recipe.total_minutes}분")
            if selected_tags:
                st.caption(f"선택 재료 {matching}개 포함")
            if st.button("메뉴 자세히 보기", key=f"open-{recipe.folder}", use_container_width=True):
                st.session_state.recipe_folder = recipe.folder
                st.session_state.phase = "detail"
                st.rerun()


def render_detail(recipe: Recipe) -> None:
    if st.button("← 메뉴 목록", key="back-home"):
        go_to("home")
        st.rerun()

    st.markdown(f'<h1 class="main-title">{recipe.title}</h1>', unsafe_allow_html=True)
    st.caption(f"1인분 · 총 소요 시간 약 {recipe.total_minutes}분")
    st.image(str(asset_path(recipe, "finished")), use_column_width=True)

    st.subheader("오늘의 재료")
    st.markdown("\n".join(f"- {ingredient}" for ingredient in recipe.ingredients))

    if recipe.variant == "A":
        with st.expander("도구 대체 팁 · 전자레인지 도움말"):
            st.markdown(
                "- 칼과 도마 대신 전자레인지용 그릇 안에서 주방가위로 자르세요.\n"
                "- 전자레인지용 그릇만 사용하고, 금속 장식이 있는 그릇이나 밀폐 뚜껑은 쓰지 마세요.\n"
                "- 접시는 틈을 남겨 덮고, 뜨거운 그릇은 마른 행주나 오븐 장갑으로 잡으세요.\n"
                "- 출력이 불확실하면 1분부터 짧게 돌리고, 상태를 확인하며 20초씩 추가하세요."
            )
    else:
        with st.expander("도구와 화력 도움말"):
            st.markdown(
                "- 강불: 물을 빠르게 끓이거나 팬을 달굴 때 사용해요.\n"
                "- 중불: 재료를 고르게 익히고 볶을 때 사용해요.\n"
                "- 약불: 양념이 타지 않게 천천히 익히거나 마무리할 때 사용해요."
            )

    savings = calculate_savings(recipe.title)
    st.subheader("오늘의 절감액")
    cost_columns = st.columns(3)
    cost_columns[0].metric("1인분 재료비", f"{savings['ingredient_cost']:,}원")
    cost_columns[1].metric("배달 총액", f"{savings['delivery_total']:,}원")
    cost_columns[2].metric("절감액", f"{savings['savings']:,}원")
    st.caption(
        f"배달 음식값 {savings['delivery_price']:,}원 + 배달비 {savings['delivery_fee']:,}원"
    )

    st.subheader("요리 순서 한눈에 보기")
    st.image(str(asset_path(recipe, "infographic")), use_column_width=True)

    with st.expander("배달 가격 비교 기준"):
        for source in recipe.sources:
            st.markdown(f"- {source}")

    if st.button("요리 시작하기", type="primary", use_container_width=True):
        st.session_state.step_index = 0
        st.session_state.phase = "cook"
        st.session_state.auto_advance = False
        st.rerun()


def advance_step(recipe: Recipe, step_index: int) -> None:
    if step_index + 1 == len(recipe.steps):
        st.session_state.phase = "done"
        return
    st.session_state.step_index = step_index + 1


def render_cooking(recipe: Recipe) -> None:
    step_index = st.session_state.step_index
    step = recipe.steps[step_index]
    st.markdown(f'<h1 class="main-title">{recipe.title}</h1>', unsafe_allow_html=True)
    st.caption(f"STEP {step_index + 1} / {len(recipe.steps)}")

    progress_columns = st.columns(len(recipe.steps))
    for index, column in enumerate(progress_columns):
        state = "complete" if index < step_index else "current" if index == step_index else "upcoming"
        with column:
            st.markdown(
                f'<div class="step-marker {state}">{index + 1}</div>',
                unsafe_allow_html=True,
            )

    badge, setting = st.columns([1, 2])
    with badge:
        if recipe.variant == "A" and step.microwave_seconds_700w is not None:
            seconds = selected_microwave_seconds(step)
            time_label = (
                f"전자레인지 {st.session_state.microwave_wattage} · 약 {format_duration(seconds)}"
                if seconds is not None
                else "출력 모름 · 1분부터 짧게 확인"
            )
        else:
            time_label = f"예상 약 {format_duration(step.seconds)}"
        st.markdown(f'<div class="time-badge">⏱ {time_label}</div>', unsafe_allow_html=True)
    with setting:
        st.checkbox(
            "자동 다음 단계 (단계 시간)",
            key="auto_advance",
            help="단계별 안내 시간에 맞춰 자동으로 다음 단계로 이동합니다.",
        )

    st.subheader(step.title)
    st.image(
        step_image_canvas(str(asset_path(recipe, "image", step_index + 1))),
        use_column_width=True,
    )
    st.info(cooking_instruction(step))

    audio_base64 = ""
    audio_bytes = read_asset(str(asset_path(recipe, "voice", step_index + 1)))
    audio_base64 = base64.b64encode(audio_bytes).decode("ascii")
    microwave_step = recipe.variant == "A" and step.microwave_seconds_700w is not None
    cook_seconds = selected_microwave_seconds(step) if microwave_step else step.seconds
    event: Any = CONTROLS_COMPONENT(
        audio_base64=audio_base64,
        auto_advance=st.session_state.auto_advance and (not microwave_step or cook_seconds is not None),
        cook_seconds=cook_seconds if cook_seconds is not None else 60,
        heating_step=microwave_step,
        step_number=step_index + 1,
        can_go_back=step_index > 0,
        colors=THEME_PALETTES[st.session_state.theme],
        key=f"controls-{recipe.folder}-{step_index + 1}",
        default=None,
    )

    if isinstance(event, dict) and event.get("step_number") == step_index + 1:
        event_id = event.get("event_id")
        if event_id and event_id != st.session_state.get("last_control_event_id"):
            st.session_state.last_control_event_id = event_id
            if event.get("action") == "previous" and step_index > 0:
                st.session_state.step_index = step_index - 1
                st.rerun()
            if event.get("action") == "next":
                advance_step(recipe, step_index)
                st.rerun()

    if st.button("요리 안내 종료", key="exit-cook"):
        st.session_state.phase = "detail"
        st.rerun()


def render_done(recipe: Recipe) -> None:
    st.markdown('<div class="eyebrow">오늘의 요리 완료</div>', unsafe_allow_html=True)
    st.markdown(f'<h1 class="main-title">{recipe.title} 완성!</h1>', unsafe_allow_html=True)
    st.image(str(asset_path(recipe, "finished")), use_column_width=True)
    st.success("수고하셨어요. 맛있게 드세요!")
    if st.button("다른 메뉴 고르기", type="primary", use_container_width=True):
        st.session_state.phase = "home"
        st.rerun()
    if st.button("이 메뉴 다시 요리하기", use_container_width=True):
        st.session_state.step_index = 0
        st.session_state.phase = "cook"
        st.rerun()


def main() -> None:
    st.set_page_config(
        page_title="세이브밀",
        page_icon="🍳",
        layout="centered",
        initial_sidebar_state="collapsed",
    )
    st.session_state.setdefault("phase", "home")
    st.session_state.setdefault("recipe_folder", RECIPES[0].folder)
    st.session_state.setdefault("step_index", 0)
    st.session_state.setdefault("auto_advance", False)
    st.session_state.setdefault("kitchen_profile", "B")
    st.session_state.setdefault("microwave_wattage", "700W")
    st.session_state.setdefault("kitchen_profile_selector", st.session_state.kitchen_profile)
    st.session_state.setdefault("microwave_wattage_selector", st.session_state.microwave_wattage)
    st.session_state.setdefault("theme", "Default")
    if st.session_state.theme not in THEME_PALETTES:
        st.session_state.theme = "Default"
    for theme_name in THEME_PALETTES:
        st.session_state.setdefault(
            theme_checkbox_key(theme_name),
            theme_name == st.session_state.theme,
        )

    _, theme_column = st.columns([12, 1])
    with theme_column:
        with st.popover("Theme"):
            for theme_name in THEME_PALETTES:
                st.checkbox(
                    theme_name,
                    key=theme_checkbox_key(theme_name),
                    on_change=select_theme,
                    args=(theme_name,),
                )

    palette = THEME_PALETTES[st.session_state.theme]
    theme_css = f"""
    :root {{ color-scheme: {palette["scheme"]}; }}
    .stApp, .stApp [data-testid="stAppViewContainer"], .stApp [data-testid="stMain"] {{
        background: {palette["background"]} !important;
        color: {palette["text"]} !important;
    }}
    .stApp [data-testid="stMarkdownContainer"],
    .stApp [data-testid="stMarkdownContainer"] p,
    .stApp [data-testid="stMarkdownContainer"] li,
    .stApp label,
    .stApp h1, .stApp h2, .stApp h3, .stApp h4 {{
        color: {palette["text"]} !important;
    }}
    .stApp [data-testid="stCaptionContainer"] p {{ color: {palette["muted"]} !important; }}
    .main-title, .eyebrow, a {{ color: {palette["accent"]} !important; }}
    .sub-title {{ color: {palette["muted"]}; }}
    .time-badge {{ background: {palette["soft"]}; color: {palette["text"]}; }}
    .step-marker {{ background: {palette["soft"]}; color: {palette["text"]}; }}
    .step-marker.current {{ background: {palette["accent"]}; color: {palette["button_text"]}; }}
    .step-marker.complete {{ background: {palette["complete"]}; color: {palette["text"]}; }}
    .stAlert {{
        background: {palette["surface"]} !important;
        color: {palette["text"]} !important;
        border-color: {palette["border"]} !important;
    }}
    [data-testid="stPopoverBody"] {{
        width: 190px !important;
        min-width: 190px !important;
        max-width: 190px !important;
        background: {palette["surface"]} !important;
        color: {palette["text"]} !important;
        border: 1px solid {palette["border"]};
        padding: .35rem !important;
    }}
    [data-testid="stPopoverBody"] > div {{
        background: {palette["surface"]} !important;
    }}
    [data-testid="stPopoverBody"] * {{ color: {palette["text"]} !important; }}
    [data-baseweb="select"] > div {{
        background: {palette["surface"]} !important;
        color: {palette["text"]} !important;
    }}
    [data-baseweb="select"] * {{ color: {palette["text"]} !important; }}
    [data-baseweb="select"] input::placeholder {{ color: {palette["muted"]} !important; }}
    [data-baseweb="menu"] {{ background: {palette["surface"]}; }}
    [data-baseweb="menu"] * {{ color: {palette["text"]} !important; }}
    div.stButton > button {{
        background: {palette["accent"]};
        color: {palette["button_text"]};
        border-color: {palette["border"]};
    }}
    div.stButton > button:hover {{
        background: {palette["accent_hover"]};
        color: {palette["button_text"]};
        border-color: {palette["accent_hover"]};
    }}
    div[data-testid="stPopover"] {{ width: fit-content; margin-left: auto; }}
    div[data-testid="stPopover"] > div > button {{
        min-height: 2rem;
        padding: .25rem .7rem;
        background: {palette["surface"]};
        color: {palette["text"]};
        border: 1px solid {palette["border"]};
    }}
    """
    st.markdown(
        f"""
        <style>
        [data-testid="stAppViewBlockContainer"] {{
            max-width: 640px !important;
            padding-top: 2rem;
            padding-bottom: 2rem;
        }}
        .main-title {{ font-size: 2rem; font-weight: 800; margin: 0; }}
        .sub-title {{ margin: .25rem 0 1.2rem; }}
        .eyebrow {{ font-size: .85rem; font-weight: 700; }}
        .time-badge {{
            display: inline-block; border-radius: 999px;
            padding: .45rem .8rem; font-weight: 700;
        }}
        .step-marker {{
            text-align: center; padding: .5rem; border-radius: 999px;
            font-weight: 700;
        }}
        div.stButton > button {{ border-radius: 12px; min-height: 2.5rem; font-weight: 700; }}
        div[data-testid="stImage"] img {{ border-radius: 16px; }}
        {theme_css}
        </style>
        """,
        unsafe_allow_html=True,
    )

    available_recipes = recipes_for_profile()
    recipe = next(
        (item for item in available_recipes if item.folder == st.session_state.recipe_folder),
        available_recipes[0],
    )
    phase = st.session_state.phase
    if phase == "home":
        render_home()
    elif phase == "detail":
        render_detail(recipe)
    elif phase == "cook":
        render_cooking(recipe)
    elif phase == "done":
        render_done(recipe)
    else:
        st.session_state.phase = "home"
        st.rerun()


if __name__ == "__main__":
    main()
