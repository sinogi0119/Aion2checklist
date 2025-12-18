import flet as ft
from datetime import datetime, timedelta
from sqlalchemy import create_engine, Column, Integer, String, Boolean, Date, ForeignKey
from sqlalchemy.orm import sessionmaker, declarative_base, relationship
import os

db_dir = "instance"
if not os.path.exists(db_dir):
    os.makedirs(db_dir)

DB_URL = "sqlite:///instance/database.db"

Base = declarative_base()

class Character(Base):
    __tablename__ = "character"
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False, unique=True)
    is_main = Column(Boolean, default=False, nullable=False)
    records = relationship("DailyRecord", back_populates="character", cascade="all, delete-orphan")

class Task(Base):
    __tablename__ = "task"
    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String, nullable=False, unique=True)
    category = Column(String, nullable=False)
    display_order = Column(Integer, default=0)
    records = relationship("DailyRecord", back_populates="task")

class DailyRecord(Base):
    __tablename__ = "daily_record"
    id = Column(Integer, primary_key=True, autoincrement=True)
    character_id = Column(Integer, ForeignKey("character.id"), nullable=False, index=True)
    task_id = Column(Integer, ForeignKey("task.id"), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    completed = Column(Boolean, default=False, nullable=False)
    character = relationship("Character", back_populates="records")
    task = relationship("Task", back_populates="records")

engine = create_engine(DB_URL, echo=False, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base.metadata.create_all(engine)

initial_schedules = [
    {"title": "출첵", "category": "daily", "order": 1},
    {"title": "사명 일퀘", "category": "daily", "order": 2},
    {"title": "이벤트 상점", "category": "daily", "order": 3},
    {"title": "보급의뢰", "category": "daily", "order": 4},
]

middle_schedules = [
    {"title": "일던", "category": "weekly", "order": 1},
    {"title": "각성전", "category": "weekly", "order": 2},
    {"title": "토벌전", "category": "weekly", "order": 3},
    {"title": "전장", "category": "weekly", "order": 4},
    {"title": "시즌미션", "category": "weekly", "order": 5},
    {"title": "악몽", "category": "weekly", "order": 6},
    {"title": "마을지령서", "category": "weekly", "order": 7},
    {"title": "어비스지령서", "category": "weekly", "order": 8},
    {"title": "특수상점 오드에너지", "category": "weekly", "order": 9},
    {"title": "물질변환 오드에너지", "category": "weekly", "order": 10},
]

def get_week_wednesday(target_date):
    weekday = target_date.weekday()
    if weekday < 2:
        days_since_wednesday = weekday + 5
        wednesday = target_date - timedelta(days=days_since_wednesday)
    else:
        days_since_wednesday = weekday - 2
        wednesday = target_date - timedelta(days=days_since_wednesday)
    return wednesday

def initialize_tasks():
    with SessionLocal() as db:
        existing_count = db.query(Task).count()
        if existing_count == 0:
            all_schedules = initial_schedules + middle_schedules
            for schedule in all_schedules:
                db.add(Task(
                    title=schedule["title"],
                    category=schedule["category"],
                    display_order=schedule["order"]
                ))
            db.commit()

def main(page: ft.Page):
    page.title = "Aion2Checklist"
    page.window.width = 780
    page.window.height = 700
    page.bgcolor = ft.Colors.WHITE
    initialize_tasks()
    current_character = None
    current_date = datetime.today().date()
    edit_mode = False

    def load_characters():
        with SessionLocal() as db:
            chars = db.query(Character).all()
            return [{'id': c.id, 'name': c.name, 'is_main': c.is_main} for c in chars]

    def add_character(name, is_main=False):
        with SessionLocal() as db:
            existing = db.query(Character).filter(Character.name == name).first()
            if not existing:
                new_char = Character(name=name, is_main=is_main)
                db.add(new_char)
                db.commit()
                db.refresh(new_char)
                return {'id': new_char.id, 'name': new_char.name, 'is_main': new_char.is_main}
            return None

    def update_character_name(character_id, new_name):
        with SessionLocal() as db:
            existing = db.query(Character).filter(Character.name == new_name, Character.id != character_id).first()
            if existing:
                return None
            char = db.query(Character).filter(Character.id == character_id).first()
            if char:
                char.name = new_name
                db.commit()
                db.refresh(char)
                return {'id': char.id, 'name': char.name, 'is_main': char.is_main}
            return None

    def delete_character(character_id):
        with SessionLocal() as db:
            db.query(Character).filter(Character.id == character_id).delete()
            db.commit()

    def load_tasks_by_category(category):
        with SessionLocal() as db:
            tasks = db.query(Task).filter(Task.category == category).order_by(Task.display_order).all()
            return [{'id': t.id, 'title': t.title, 'category': t.category} for t in tasks]

    def load_record(character_id, task_id, target_date, category):
        with SessionLocal() as db:
            if category == "weekly":
                target_date = get_week_wednesday(target_date)
            record = db.query(DailyRecord).filter(
                DailyRecord.character_id == character_id,
                DailyRecord.task_id == task_id,
                DailyRecord.date == target_date
            ).first()
            return record.completed if record else False

    def save_record(character_id, task_id, target_date, completed, category):
        with SessionLocal() as db:
            if category == "weekly":
                target_date = get_week_wednesday(target_date)
            record = db.query(DailyRecord).filter(
                DailyRecord.character_id == character_id,
                DailyRecord.task_id == task_id,
                DailyRecord.date == target_date
            ).first()
            if record:
                record.completed = completed
            else:
                db.add(DailyRecord(
                    character_id=character_id,
                    task_id=task_id,
                    date=target_date,
                    completed=completed
                ))
            db.commit()

    def add_task(title, category):
        with SessionLocal() as db:
            existing = db.query(Task).filter(Task.title == title).first()
            if not existing:
                max_order = db.query(Task).filter(Task.category == category).order_by(Task.display_order.desc()).first()
                new_order = (max_order.display_order + 1) if max_order else 1
                new_task = Task(title=title, category=category, display_order=new_order)
                db.add(new_task)
                db.commit()

    def update_task_name(task_id, new_name):
        with SessionLocal() as db:
            task = db.query(Task).filter(Task.id == task_id).first()
            if task:
                task.title = new_name
                db.commit()

    def delete_task(task_id):
        with SessionLocal() as db:
            db.query(DailyRecord).filter(DailyRecord.task_id == task_id).delete()
            db.query(Task).filter(Task.id == task_id).delete()
            db.commit()

    def switch_character(character):
        nonlocal current_character
        current_character = character
        update_ui()

    def change_date(delta_days):
        nonlocal current_date
        current_date = current_date + timedelta(days=delta_days)
        update_ui()

    def go_to_today():
        nonlocal current_date
        current_date = datetime.today().date()
        update_ui()

    def toggle_edit_mode(e):
        nonlocal edit_mode
        edit_mode = not edit_mode
        edit_btn.icon = ft.Icons.EDIT_OFF if edit_mode else ft.Icons.EDIT
        edit_btn.icon_color = ft.Colors.BLUE_400 if edit_mode else "gray"
        add_btn.visible = edit_mode
        update_ui()

    def show_snackbar(message):
        page.snack_bar = ft.SnackBar(content=ft.Text(message))
        page.snack_bar.open = True
        page.update()

    def handle_edit_task(task):
        def dialog_result(e):
            if e.control.text == "변경":
                new_name = task_name_field.value.strip()
                if new_name:
                    update_task_name(task['id'], new_name)
                    page.close(dlg_modal)
                    update_ui()
                    show_snackbar(f"'{new_name}'으로 변경됨")
                else:
                    page.close(dlg_modal)
            else:
                page.close(dlg_modal)
        task_name_field = ft.TextField(
            label="새 이름",
            value=task['title'],
            autofocus=True,
            width=300
        )
        dlg_modal = ft.AlertDialog(
            modal=True,
            title=ft.Text(f"'{task['title']}' 이름 변경"),
            content=task_name_field,
            actions=[
                ft.TextButton("취소", on_click=dialog_result),
                ft.TextButton("변경", on_click=dialog_result),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
            bgcolor=ft.Colors.WHITE,
        )
        page.open(dlg_modal)

    def handle_delete_task(task):
        def confirm_result(e):
            if e.control.text == "삭제":
                delete_task(task['id'])
                page.close(confirm_dlg)
                update_ui()
                show_snackbar(f"'{task['title']}' 삭제됨")
            else:
                page.close(confirm_dlg)
        confirm_dlg = ft.AlertDialog(
            modal=True,
            title=ft.Text("일정 삭제"),
            content=ft.Text(f"'{task['title']}'을(를) 정말 삭제하시겠습니까?"),
            actions=[
                ft.TextButton("취소", on_click=confirm_result),
                ft.TextButton("삭제", on_click=confirm_result),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
            bgcolor=ft.Colors.WHITE,
        )
        page.open(confirm_dlg)

    def handle_add_task(e):
        def dialog_result(e):
            if e.control.text == "추가":
                task_name = task_name_field.value.strip()
                category = category_dropdown.value
                if task_name and category:
                    add_task(task_name, category)
                    page.close(dlg_modal)
                    update_ui()
                    show_snackbar(f"'{task_name}' 일정 추가됨")
                else:
                    show_snackbar("이름과 카테고리를 선택하세요")
            else:
                page.close(dlg_modal)
        task_name_field = ft.TextField(
            label="일정 이름",
            autofocus=True,
            width=300
        )
        category_dropdown = ft.Dropdown(
            label="카테고리",
            options=[
                ft.dropdown.Option("daily", "일일"),
                ft.dropdown.Option("weekly", "주간"),
            ],
            width=300
        )
        dlg_modal = ft.AlertDialog(
            modal=True,
            title=ft.Text("일정 추가"),
            content=ft.Column([
                task_name_field,
                category_dropdown,
            ], spacing=10),
            actions=[
                ft.TextButton("취소", on_click=dialog_result),
                ft.TextButton("추가", on_click=dialog_result),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
            bgcolor=ft.Colors.WHITE,
        )
        page.open(dlg_modal)

    def create_checklist_item(task):
        completed = load_record(current_character['id'], task['id'], current_date, task['category'])
        def on_click(e):
            if not edit_mode:
                new_value = not completed
                save_record(current_character['id'], task['id'], current_date, new_value, task['category'])
                update_ui()
        edit_buttons = ft.Row([
            ft.IconButton(
                icon=ft.Icons.EDIT,
                icon_size=18,
                tooltip="편집",
                on_click=lambda e, t=task: handle_edit_task(t),
                padding=0,
                width=24,
                height=24,
            ),
            ft.IconButton(
                icon=ft.Icons.DELETE,
                icon_size=18,
                icon_color="red",
                tooltip="삭제",
                on_click=lambda e, t=task: handle_delete_task(t),
                padding=0,
                width=24,
                height=24,
            ),
        ], spacing=0, visible=edit_mode)
        return ft.Container(
            content=ft.Row(
                controls=[
                    ft.Icon(
                        name=ft.Icons.CHECK_CIRCLE if completed else ft.Icons.CIRCLE_OUTLINED,
                        color=ft.Colors.BLUE_400 if completed else ft.Colors.GREY_400,
                        size=22,
                    ),
                    ft.Text(
                        task['title'],
                        size=16,
                        expand=True,
                        color=ft.Colors.BLACK87 if not completed else ft.Colors.BLUE_400,
                    ),
                    edit_buttons,
                ],
                spacing=8,
                alignment=ft.MainAxisAlignment.START,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.padding.symmetric(vertical=6, horizontal=8),
            margin=ft.margin.symmetric(vertical=1, horizontal=0),
            border=ft.border.all(1, ft.Colors.GREY_300 if not completed else ft.Colors.BLUE_400),
            border_radius=8,
            bgcolor=ft.Colors.WHITE if not completed else ft.Colors.BLUE_50,
            on_click=on_click,
            height=36,
        )

    def update_ui():
        if current_character is None:
            return
        daily_tasks = load_tasks_by_category("daily")
        weekly_tasks = load_tasks_by_category("weekly")
        left_checklist = [create_checklist_item(task) for task in daily_tasks]
        middle_checklist = [create_checklist_item(task) for task in weekly_tasks]
        wednesday = get_week_wednesday(current_date)
        date_text.value = f"일일: {current_date.strftime('%Y-%m-%d')} | 주간: {wednesday.strftime('%Y-%m-%d')}(수) - {current_character['name']}"
        left_container.content.controls = [
            ft.Text("일일", size=18, weight="bold"),
            *left_checklist
        ]
        middle_container.content.controls = [
            ft.Text("주간", size=18, weight="bold"),
            *middle_checklist
        ]
        update_character_buttons()
        page.update()

    def update_character_buttons():
        characters = load_characters()
        buttons = []
        for char in characters:
            btn_style = ft.ButtonStyle(
                bgcolor=ft.Colors.BLUE_400 if char['is_main'] else ft.Colors.GREEN_400
            )
            btn = ft.ElevatedButton(
                char['name'],
                on_click=lambda e, c=char: switch_character(c),
                style=btn_style
            )
            buttons.append(btn)
        character_switch.controls = buttons
        page.update()

    def open_settings_drawer(e):
        nonlocal current_character
        def update_character_list():
            characters = load_characters()
            char_list_items = []
            for char in characters:
                char_row = ft.Container(
                    content=ft.Row(
                        controls=[
                            ft.Text(
                                char['name'],
                                size=16,
                                weight="bold" if char['is_main'] else "normal",
                                color=ft.Colors.BLUE_400 if char['is_main'] else None,
                            ),
                            ft.Row([
                                ft.IconButton(
                                    icon=ft.Icons.EDIT,
                                    icon_size=20,
                                    tooltip="이름 변경",
                                    on_click=lambda e, c=char: handle_rename_character(c)
                                ),
                                ft.IconButton(
                                    icon=ft.Icons.DELETE,
                                    icon_size=20,
                                    icon_color="red",
                                    tooltip="삭제",
                                    on_click=lambda e, c=char: handle_delete_character(c),
                                    disabled=char['is_main']
                                ) if not char['is_main'] else ft.Container(),
                            ], spacing=5)
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    padding=ft.padding.symmetric(vertical=8, horizontal=10),
                    margin=ft.margin.only(bottom=4),
                    bgcolor=ft.Colors.WHITE,
                    border_radius=6,
                )
                char_list_items.append(char_row)
            char_list_column.controls = char_list_items
            page.update()
        def handle_add_character(e):
            def dialog_result(e):
                if e.control.text == "추가":
                    new_name = name_field.value.strip()
                    if new_name:
                        result = add_character(new_name, is_main=False)
                        if result:
                            page.close(dlg_modal)
                            update_character_list()
                            update_character_buttons()
                            show_snackbar(f"'{new_name}' 추가됨")
                        else:
                            show_snackbar("이미 존재하는 이름")
                    else:
                        page.close(dlg_modal)
                else:
                    page.close(dlg_modal)
            name_field = ft.TextField(
                label="캐릭터 이름",
                autofocus=True,
                width=300
            )
            dlg_modal = ft.AlertDialog(
                modal=True,
                title=ft.Text("부캐릭터 추가"),
                content=name_field,
                actions=[
                    ft.TextButton("취소", on_click=dialog_result),
                    ft.TextButton("추가", on_click=dialog_result),
                ],
                actions_alignment=ft.MainAxisAlignment.END,
                bgcolor=ft.Colors.WHITE,
            )
            page.open(dlg_modal)
        def handle_rename_character(character):
            def dialog_result(e):
                nonlocal current_character
                if e.control.text == "변경":
                    new_name = name_field.value.strip()
                    if new_name:
                        result = update_character_name(character['id'], new_name)
                        if result:
                            page.close(dlg_modal)
                            update_character_list()
                            update_character_buttons()
                            if current_character and current_character['id'] == character['id']:
                                current_character = result
                                update_ui()
                            show_snackbar(f"'{new_name}'으로 변경됨")
                        else:
                            show_snackbar("이미 존재하는 이름")
                    else:
                        page.close(dlg_modal)
                else:
                    page.close(dlg_modal)
            name_field = ft.TextField(
                label="새 이름",
                value=character['name'],
                autofocus=True,
                width=300
            )
            dlg_modal = ft.AlertDialog(
                modal=True,
                title=ft.Text(f"'{character['name']}' 이름 변경"),
                content=name_field,
                actions=[
                    ft.TextButton("취소", on_click=dialog_result),
                    ft.TextButton("변경", on_click=dialog_result),
                ],
                actions_alignment=ft.MainAxisAlignment.END,
                bgcolor=ft.Colors.WHITE,
            )
            page.open(dlg_modal)

        def handle_delete_character(character):
            def confirm_result(e):
                if e.control.text == "삭제":
                    delete_character(character['id'])
                    if current_character and current_character['id'] == character['id']:
                        chars = load_characters()
                        if chars:
                            switch_character(chars[0])
                    page.close(confirm_dlg)
                    update_character_list()
                    update_character_buttons()
                    show_snackbar(f"'{character['name']}' 삭제됨")
                else:
                    page.close(confirm_dlg)
            confirm_dlg = ft.AlertDialog(
                modal=True,
                title=ft.Text("캐릭터 삭제"),
                content=ft.Text(f"'{character['name']}'을(를) 정말 삭제하시겠습니까?\n모든 기록이 함께 삭제됩니다."),
                actions=[
                    ft.TextButton("취소", on_click=confirm_result),
                    ft.TextButton("삭제", on_click=confirm_result),
                ],
                actions_alignment=ft.MainAxisAlignment.END,
                bgcolor=ft.Colors.WHITE,
            )
            page.open(confirm_dlg)
        char_list_column = ft.Column([], spacing=0, scroll=ft.ScrollMode.AUTO)
        add_button = ft.ElevatedButton(
            "부캐릭터 추가",
            icon=ft.Icons.ADD,
            on_click=handle_add_character,
            expand=True,
        )

        def close_settings(e):
            page.close(settings_modal)
        settings_modal = ft.AlertDialog(
            modal=True,
            title=ft.Text("캐릭터 관리", size=24, weight="bold"),
            content=ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Container(
                            content=char_list_column,
                            height=400,
                            border=ft.border.all(1, "lightgray"),
                        ),
                    ],
                    spacing=10,
                ),
                width=400,
                padding=10,
                bgcolor=ft.Colors.WHITE,
            ),
            actions=[
                add_button,
                ft.TextButton("닫기", on_click=close_settings),
            ],
            actions_alignment=ft.MainAxisAlignment.CENTER,
            inset_padding=0,
            bgcolor=ft.Colors.WHITE,
        )
        
        update_character_list()
        page.open(settings_modal)

    def handle_initial_setup():
        nonlocal current_character
        def setup_result(e):
            nonlocal current_character
            if e.control.text == "시작":
                main_name = main_name_field.value.strip()
                if main_name:
                    result = add_character(main_name, is_main=True)
                    if result:
                        page.close(setup_modal)
                        current_character = result
                        wednesday = get_week_wednesday(current_date)
                        date_text.value = f"일일: {current_date.strftime('%Y-%m-%d')} | 주간: {wednesday.strftime('%Y-%m-%d')}(수) - {current_character['name']}"
                        update_character_buttons()
                        update_ui()
                        page.update()
                        show_snackbar(f"'{main_name}' 본캐릭터로 설정됨")
                    else:
                        show_snackbar("캐릭터 생성 실패")
                else:
                    show_snackbar("캐릭터 이름을 입력하세요")
        main_name_field = ft.TextField(
            label="본캐릭터 이름",
            autofocus=True,
            width=300,
            hint_text="캐릭터 이름을 입력하세요"
        )
        setup_modal = ft.AlertDialog(
            modal=True,
            title=ft.Text("Aion2Checklist 초기 설정"),
            content=ft.Column([
                ft.Text("본캐릭터 이름 설정"),
                main_name_field,
            ], tight=True, spacing=10),
            actions=[
                ft.TextButton("시작", on_click=setup_result),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
            bgcolor=ft.Colors.WHITE,
        )
        page.open(setup_modal)
    characters = load_characters()
    if characters:
        current_character = characters[0]
    wednesday = get_week_wednesday(current_date)
    date_text = ft.Text(
        f"일일: {current_date.strftime('%Y-%m-%d')} | 주간: {wednesday.strftime('%Y-%m-%d')}(수)" + 
        (f" - {current_character['name']}" if current_character else ""), 
        size=20, 
        weight="bold"
    )
    version_text = ft.Text("Version 1.3 (dev by sinogi0119)", size=12, weight="bold", color="gray")
    date_nav = ft.Row(
        controls=[
            ft.IconButton(icon=ft.Icons.ARROW_BACK, on_click=lambda e: change_date(-1), tooltip="이전 날"),
            ft.ElevatedButton("오늘", on_click=lambda e: go_to_today()),
            ft.IconButton(icon=ft.Icons.ARROW_FORWARD, on_click=lambda e: change_date(1), tooltip="다음 날"),
        ],
        alignment=ft.MainAxisAlignment.CENTER,
    )
    edit_btn = ft.IconButton(
        icon=ft.Icons.EDIT,
        icon_color="gray",
        tooltip="일정 편집 모드",
        on_click=toggle_edit_mode
    )
    add_btn = ft.IconButton(
        icon=ft.Icons.ADD,
        icon_color="gray",
        tooltip="일정 추가",
        on_click=handle_add_task,
        visible=False
    )
    settings_btn = ft.IconButton(
        icon=ft.Icons.SETTINGS,
        icon_color="gray",
        tooltip="캐릭터 관리",
        on_click=open_settings_drawer
    )
    character_switch = ft.Row(
        controls=[],
        alignment=ft.MainAxisAlignment.CENTER,
        wrap=True,
    )
    left_container = ft.Container(
        content=ft.Column(
            controls=[],
            alignment=ft.MainAxisAlignment.START,
            horizontal_alignment=ft.CrossAxisAlignment.START,
            spacing=2,
            scroll=ft.ScrollMode.AUTO,
        ),
        padding=10,
        margin=5,
        border=ft.border.all(1, "black"),
        width=350,
        height=450,
    )
    middle_container = ft.Container(
        content=ft.Column(
            controls=[],
            alignment=ft.MainAxisAlignment.START,
            horizontal_alignment=ft.CrossAxisAlignment.START,
            spacing=2,
            scroll=ft.ScrollMode.AUTO,
        ),
        padding=10,
        margin=5,
        border=ft.border.all(1, "black"),
        width=350,
        height=450,
    )
    if current_character:
        update_ui()
    page.add(
        ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        date_text,
                        ft.Row([
                            edit_btn,
                            add_btn,
                            settings_btn,
                        ], spacing=0),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                date_nav,
                character_switch,
                ft.Row(
                    controls=[
                        left_container,
                        middle_container,
                    ],
                    alignment=ft.MainAxisAlignment.START,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                ),
                ft.Container(
                    content=version_text,
                    alignment=ft.alignment.bottom_right,
                    padding=ft.padding.only(right=10, bottom=10)
                ),
            ],
            alignment=ft.MainAxisAlignment.START,
            horizontal_alignment=ft.CrossAxisAlignment.START,
            expand=True,
        )
    )
    if not characters:
        handle_initial_setup()

if __name__ == "__main__":
    ft.app(target=main)