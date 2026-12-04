# -*- coding: utf-8 -*-
"""73ML SaveEditor Mobile - Android touch UI for v8.1.1 core."""
import os
import json
import shutil
import tempfile
import traceback
from pathlib import Path
from functools import partial

from kivy.app import App
from kivy.core.text import LabelBase
from kivy.graphics import Color, Rectangle, RoundedRectangle
from kivy.clock import Clock
from kivy.metrics import dp, sp
from kivy.core.window import Window
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.screenmanager import ScreenManager, Screen, NoTransition
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.spinner import Spinner, SpinnerOption
from kivy.uix.checkbox import CheckBox
from kivy.uix.popup import Popup
from kivy.uix.widget import Widget

import mobile_core as core
import android_storage

APP_NAME = "73ML 足球存档修改器"
REQUEST_OPEN = 7301
REQUEST_SAVE = 7302

# 统一的深色专业界面主题
BG = (0.040, 0.055, 0.080, 1)
SURFACE = (0.085, 0.120, 0.175, 1)
SURFACE_ALT = (0.115, 0.160, 0.230, 1)
FIELD_BG = (0.145, 0.195, 0.275, 1)
FIELD_FOCUS = (0.180, 0.255, 0.355, 1)
TEXT = (0.985, 0.990, 1.0, 1)
MUTED = (0.84, 0.88, 0.95, 1)
ACCENT = (0.20, 0.55, 0.96, 1)
BUTTON_BG = (0.13, 0.19, 0.28, 1)

# Noto Sans SC 随 APK 一起打包；同时兼容部分安卓系统字体路径。
_FONT_CANDIDATES = (
    Path(__file__).resolve().parent / "assets" / "fonts" / "NotoSansSC.ttf",
    Path("/system/fonts/NotoSansCJK-Regular.ttc"),
    Path("/system/fonts/NotoSansSC-Regular.otf"),
    Path("/system/fonts/DroidSansFallback.ttf"),
)
UI_FONT = "Roboto"
for _font_path in _FONT_CANDIDATES:
    if _font_path.is_file():
        try:
            LabelBase.register(name="73MLCJK", fn_regular=str(_font_path))
            UI_FONT = "73MLCJK"
            break
        except Exception:
            continue


def _paint_rounded(widget, color, radius=12):
    with widget.canvas.before:
        fill = Color(*color)
        shape = RoundedRectangle(pos=widget.pos, size=widget.size,
                                 radius=[dp(radius)] * 4)
    def sync(*_):
        shape.pos = widget.pos
        shape.size = widget.size
    widget.bind(pos=sync, size=sync)
    return fill, shape


class SurfaceButton(Button):
    def __init__(self, surface_color=BUTTON_BG, **kwargs):
        self._surface_color = surface_color
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self.border = (0, 0, 0, 0)
        self.font_name = UI_FONT
        self.color = TEXT
        self.padding = (dp(12), dp(8))
        with self.canvas.before:
            self._shape_color = Color(*self._surface_color)
            self._shape = RoundedRectangle(pos=self.pos, size=self.size,
                                           radius=[dp(11)] * 4)
        self.bind(pos=self._sync_shape, size=self._sync_shape, state=self._sync_shape)

    def _sync_shape(self, *_):
        self._shape.pos = self.pos
        self._shape.size = self.size
        if self.state == "down":
            self._shape_color.rgba = tuple(max(0, c * 0.78) for c in self._surface_color[:3]) + (1,)
        else:
            self._shape_color.rgba = self._surface_color

    def set_surface_color(self, color):
        self._surface_color = color
        self._sync_shape()


class SurfaceTextInput(TextInput):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_active = ""
        self.background_color = (0, 0, 0, 0)
        self.font_name = UI_FONT
        self.foreground_color = TEXT
        self.hint_text_color = MUTED
        self.cursor_color = (0.38, 0.72, 1, 1)
        self.selection_color = (0.16, 0.43, 0.78, 0.45)
        with self.canvas.before:
            self._field_color = Color(*FIELD_BG)
            self._field_shape = RoundedRectangle(pos=self.pos, size=self.size,
                                                 radius=[dp(10)] * 4)
        self.bind(pos=self._sync_field, size=self._sync_field, focus=self._sync_field)

    def _sync_field(self, *_):
        self._field_shape.pos = self.pos
        self._field_shape.size = self.size
        self._field_color.rgba = FIELD_FOCUS if self.focus else FIELD_BG


class CJKSpinnerOption(SpinnerOption):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.font_name = UI_FONT
        self.font_size = sp(13)
        self.color = TEXT
        self.background_normal = ""
        self.background_color = BUTTON_BG


def _label(text, size=14, color=TEXT, **kwargs):
    height = kwargs.pop("height", 34)
    halign = kwargs.pop("halign", "left")
    valign = kwargs.pop("valign", "middle")
    bold = kwargs.pop("bold", size >= 17)
    label = Label(text=str(text), font_name=UI_FONT, font_size=sp(size), color=color,
                  size_hint_y=None, height=dp(height), halign=halign,
                  valign=valign, bold=bold, **kwargs)
    label.bind(width=lambda instance, width: setattr(
        instance, "text_size", (max(dp(1), width - dp(6)), None)))
    return label


def _button(text, callback, height=46, color=BUTTON_BG):
    button = SurfaceButton(text=text, surface_color=color, size_hint_y=None,
                           height=dp(height), font_size=sp(13), font_name=UI_FONT)
    button.bind(on_release=lambda *_: callback())
    return button


def _field(hint, text="", multiline=False, height=48, input_filter=None):
    return SurfaceTextInput(text=str(text), hint_text=hint, multiline=multiline,
                            size_hint_y=None, height=dp(height),
                            padding=(dp(13), dp(11)), font_size=sp(14),
                            input_filter=input_filter)


class ScrollColumn(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", spacing=dp(10),
                         padding=(dp(10), dp(10), dp(10), dp(18)), **kwargs)
        self.size_hint_y = None
        self.bind(minimum_height=self.setter("height"))


class BaseScreen(Screen):
    def __init__(self, app, name, title, **kwargs):
        super().__init__(name=name, **kwargs)
        self.app = app
        root = BoxLayout(orientation="vertical", spacing=dp(6),
                         padding=(dp(8), dp(5), dp(8), dp(5)))
        _paint_rounded(root, SURFACE, 14)
        title_bar = BoxLayout(size_hint_y=None, height=dp(48),
                              padding=(dp(8), 0), spacing=dp(8))
        title_bar.add_widget(_label(title, 19, TEXT, height=44, bold=True))
        root.add_widget(title_bar)
        self.scroll = ScrollView(do_scroll_x=False, bar_width=dp(3),
                                 scroll_type=["bars", "content"])
        self.body = ScrollColumn(size_hint_y=None)
        self.scroll.add_widget(self.body)
        root.add_widget(self.scroll)
        self.add_widget(root)

    def clear(self):
        self.body.clear_widgets()

    def add_label(self, text, size=14, color=MUTED, height=32):
        self.body.add_widget(_label(text, size, color, height=height,
                                    bold=size >= 17))

    def add_button(self, text, cb, height=48):
        primary_words = ("创建", "导出", "应用", "强化", "最大化", "签入", "记录", "保存")
        color = ACCENT if any(word in str(text) for word in primary_words) else BUTTON_BG
        self.body.add_widget(_button(text, cb, height, color=color))

    def add_field(self, hint, text="", **kwargs):
        # Keep the field name visible after a value has been entered; placeholder-only
        # labels disappear as soon as the TextInput contains its default value.
        label_height = 40 if len(str(hint)) > 30 else 26
        self.body.add_widget(_label(hint, 12, MUTED, height=label_height, bold=False))
        w = _field("", text, **kwargs)
        self.body.add_widget(w)
        return w

    def add_spinner(self, values, text, cb=None, height=46, label=None):
        if label:
            self.body.add_widget(_label(label, 12, MUTED, height=26, bold=False))
        s = Spinner(text=text, values=list(values), size_hint_y=None,
                    height=dp(height), background_normal="",
                    background_color=BUTTON_BG, color=TEXT,
                    font_name=UI_FONT, font_size=sp(13),
                    option_cls=CJKSpinnerOption)
        if cb:
            s.bind(text=lambda _, v: cb(v))
        self.body.add_widget(s)
        return s


class MobileEditor(App):
    def build(self):
        self.title = APP_NAME
        Window.clearcolor = BG
        # 软键盘弹出时将当前输入框滚动到可见区域，适配小屏安卓设备。
        Window.softinput_mode = "below_target"
        self.model = None
        self.player_selection = set()
        self.catalog_model = None
        self.teams = []
        self.catalog_players = []
        self.selected_world = {}
        self.create_team = None
        self._picker_callback = None
        self._activity_bound = False
        self._pending_export_model = None
        self._pending_export_local = None
        self._status = "请打开存档或创建新存档"
        self.sm = ScreenManager(transition=NoTransition())
        self.screens = {}
        for name, title in [
            ("home", "存档概览"), ("players", "球员编辑"), ("skills", "技巧编辑"),
            ("signing", "签约球员"), ("finance", "转会资金 / 财务"), ("season", "赛季积分 / 荣誉"),
            ("coaches", "教练卡"), ("squads", "阵容 / 战术"), ("career", "生涯培养"),
            ("agents", "经纪人 / 球探"), ("advanced", "全部字段 / 高级编辑"), ("create", "手动创建新存档")]:
            sc = BaseScreen(self, name, title)
            self.screens[name] = sc
            self.sm.add_widget(sc)

        root = BoxLayout(orientation="vertical", spacing=dp(8),
                         padding=(dp(10), dp(8), dp(10), dp(8)))
        with root.canvas.before:
            Color(*BG)
            root_bg = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=lambda instance, value: setattr(root_bg, "pos", value),
                  size=lambda instance, value: setattr(root_bg, "size", value))

        header = BoxLayout(size_hint_y=None, height=dp(60), spacing=dp(6),
                           padding=(dp(10), dp(5), dp(8), dp(5)))
        _paint_rounded(header, SURFACE, 13)
        brand = BoxLayout(orientation="vertical", spacing=0)
        brand.add_widget(_label("73ML", 20, ACCENT, height=27, bold=True))
        brand.add_widget(_label("足球存档修改器 · 安卓版", 9, MUTED, height=17))
        header.add_widget(brand)
        for label, callback, color in [
            ("打开", self.open_save, BUTTON_BG),
            ("撤销", self.undo, BUTTON_BG),
            ("保存", self.save_save, ACCENT),
        ]:
            action = _button(label, callback, 42, color=color)
            action.size_hint_x = None
            action.width = dp(56)
            header.add_widget(action)
        root.add_widget(header)

        nav_frame = BoxLayout(size_hint_y=None, height=dp(50), padding=dp(3))
        _paint_rounded(nav_frame, SURFACE, 12)
        nav_scroll = ScrollView(size_hint=(1, 1), do_scroll_y=False,
                                do_scroll_x=True, bar_width=0)
        nav = BoxLayout(size_hint_x=None, spacing=dp(5),
                        padding=(dp(3), dp(2), dp(3), dp(2)))
        nav.bind(minimum_width=nav.setter("width"))
        self.nav_buttons = {}
        for name, title in [
            ("home", "概览"), ("create", "创建"), ("players", "球员"),
            ("skills", "技巧"), ("signing", "签约"), ("finance", "财务"),
            ("season", "赛季"), ("coaches", "教练"), ("squads", "阵容"),
            ("career", "培养"), ("agents", "经纪人"), ("advanced", "高级")
        ]:
            nav_button = _button(title, partial(self.go, name), 42,
                                 color=ACCENT if name == "home" else BUTTON_BG)
            nav_button.size_hint_x = None
            nav_button.width = dp(62)
            nav.add_widget(nav_button)
            self.nav_buttons[name] = nav_button
        nav_scroll.add_widget(nav)
        nav_frame.add_widget(nav_scroll)
        root.add_widget(nav_frame)

        root.add_widget(self.sm)
        status_bar = BoxLayout(size_hint_y=None, height=dp(30),
                               padding=(dp(10), 0, dp(8), 0))
        _paint_rounded(status_bar, SURFACE, 9)
        self.status_label = _label(self._status, 11, MUTED, height=28)
        status_bar.add_widget(self.status_label)
        root.add_widget(status_bar)

        self.refresh_home()
        return root

    def go(self, name):
        self.sm.current = name
        for key, button in getattr(self, "nav_buttons", {}).items():
            button.set_surface_color(ACCENT if key == name else BUTTON_BG)
        if name == 'home': self.refresh_home()
        elif name == 'players': self.refresh_players()
        elif name == 'skills': self.refresh_skills()
        elif name == 'signing': self.refresh_signing()
        elif name == 'finance': self.refresh_finance()
        elif name == 'season': self.refresh_season()
        elif name == 'coaches': self.refresh_coaches()
        elif name == 'squads': self.refresh_squads()
        elif name == 'career': self.refresh_career()
        elif name == 'agents': self.refresh_agents()
        elif name == 'advanced': self.refresh_advanced()
        elif name == 'create': self.refresh_create()

    def status(self, text):
        self._status = str(text)
        self.status_label.text = self._status

    def toast(self, title, message):
        # 紧凑、高对比度的弹窗，避免小屏设备上出现大面积空白和低对比度文字。
        content = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(7))
        content.add_widget(_label(message, 13, TEXT, height=78, valign="top"))
        popup = Popup(title=title, content=content, size_hint=(.92, None),
                      height=dp(178), auto_dismiss=True, title_font=UI_FONT,
                      title_size=sp(17), title_color=TEXT,
                      background_color=(0.105, 0.15, 0.22, 1),
                      separator_color=ACCENT,
                      overlay_color=(0.0, 0.0, 0.0, 0.30))
        content.add_widget(_button("确定", popup.dismiss, 44, color=ACCENT))
        popup.open()

    # Android Storage Access Framework. The event observer is android.activity;
    # launching the picker must be done on the actual Android Activity instance.
    def _pick_document(self, mode):
        try:
            from android import activity
            from jnius import autoclass, cast
            Intent = autoclass('android.content.Intent')
            PythonActivity = autoclass('org.kivy.android.PythonActivity')
            activity_obj = cast('android.app.Activity', PythonActivity.mActivity)

            if mode not in ('open', 'save'):
                raise ValueError('不支持的文件操作：%s' % mode)

            is_open = mode == 'open'
            intent = Intent(Intent.ACTION_OPEN_DOCUMENT if is_open else Intent.ACTION_CREATE_DOCUMENT)
            intent.addCategory(Intent.CATEGORY_OPENABLE)
            intent.setType('*/*' if is_open else 'application/octet-stream')
            if is_open:
                intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            else:
                intent.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION)
                intent.putExtra(Intent.EXTRA_TITLE, '73ML_modified.imlsave')

            if not self._activity_bound:
                activity.bind(on_activity_result=self._on_activity_result)
                self._activity_bound = True

            request_code = REQUEST_OPEN if is_open else REQUEST_SAVE
            self.status('正在打开系统文件选择器…')
            activity_obj.startActivityForResult(intent, request_code)
        except Exception as exc:
            if mode == 'save':
                self._pending_export_model = None
                self._pending_export_local = None
            self.toast('文件选择器不可用', '无法启动 Android 系统文件选择器：%s' % exc)

    def _on_activity_result(self, request_code, result_code, intent):
        """python-for-android callback; hand all UI work to Kivy's main thread."""
        try:
            request_code = int(request_code)
        except (TypeError, ValueError):
            return
        if request_code not in (REQUEST_OPEN, REQUEST_SAVE):
            return
        # Activity.onActivityResult can run on Android's UI thread. Kivy widgets,
        # popups and screen transitions must only be touched by the Kivy clock.
        Clock.schedule_once(
            lambda _dt: self._handle_activity_result(request_code, result_code, intent),
            0
        )

    def _handle_activity_result(self, request_code, result_code, intent):
        request_code = int(request_code)
        try:
            from jnius import autoclass, jarray
            Activity = autoclass('android.app.Activity')

            if int(result_code) != int(Activity.RESULT_OK):
                if request_code == REQUEST_SAVE:
                    self._pending_export_model = None
                    self._pending_export_local = None
                self.status('已取消文件操作')
                return
            if intent is None:
                raise ValueError('系统没有返回文件选择结果')
            uri = intent.getData()
            if uri is None:
                raise ValueError('系统没有返回有效的文件地址')

            PythonActivity = autoclass('org.kivy.android.PythonActivity')
            activity_obj = PythonActivity.mActivity
            resolver = activity_obj.getContentResolver()

            if request_code == REQUEST_OPEN:
                self.status('正在读取存档，请稍候…')
                raw = android_storage.read_uri_bytes(resolver, uri, jarray)
                if not raw:
                    raise ValueError('所选存档为空')
                local = os.path.join(self.user_data_dir, 'opened_save.imlsave')
                android_storage.atomic_write_bytes(local, raw)
                self.load_save(local)

            elif request_code == REQUEST_SAVE:
                self.status('正在生成并导出存档…')
                model = self._pending_export_model
                local = self._pending_export_local
                if model is None or not local:
                    raise RuntimeError('没有待导出的存档，请重新点击“保存 / 导出”')
                model.save(local)
                raw = Path(local).read_bytes()
                if not raw:
                    raise ValueError('生成的导出文件为空')

                written = android_storage.write_uri_bytes(resolver, uri, raw, jarray)
                if written != len(raw):
                    raise OSError('导出文件写入长度不完整：%s / %s' % (written, len(raw)))

                self._pending_export_model = None
                self._pending_export_local = None
                self.model = model
                self.status('存档导出成功：%s（%s 字节）' % (os.path.basename(local), written))
                self.toast('导出成功', '修改后的 .imlsave 已保存到你选择的位置。建议保留原始存档备份。')
                self.refresh_home()
        except Exception as exc:
            if request_code == REQUEST_SAVE:
                self._pending_export_model = None
                self._pending_export_local = None
            self.status('文件操作失败：%s' % exc)
            self.toast('文件操作失败', str(exc))

    def open_save(self):
        self._pick_document('open')

    def load_save(self, path):
        try:
            # Parse into a temporary model first; keep the previous session if validation fails.
            model = core.SaveModel().load(path)
            summary = model.inspect_summary()
            self.model = model
            self.player_selection.clear()
            self.status('已导入：%s · %s名球员' % (
                summary.get('summary_team') or summary.get('world_team') or '当前球队',
                summary.get('players', 0)))
            self.go('home')
            self.toast('导入成功', '球队：%s\\n球员：%s 人 · 教练卡：%s 张\\n存档已载入，可以开始修改。' % (
                summary.get('summary_team') or summary.get('world_team') or '当前球队',
                summary.get('players', 0), summary.get('coaches', 0)))
            return True
        except Exception as exc:
            self.status('导入失败：%s' % exc)
            self.toast('读取失败', str(exc))
            return False

    def undo(self):
        if not self.model:
            self.toast('没有存档', '请先打开或创建存档。')
            return
        try:
            label = self.model.undo()
            if label:
                self.status('已撤销：' + str(label))
                self.go(self.sm.current)
            else:
                self.toast('没有可撤销操作', '当前没有未撤销的修改记录。')
        except Exception as exc:
            self.toast('撤销失败', str(exc))

    def save_save(self):
        if self.model is None:
            self.toast('没有存档', '请先打开或创建存档。')
            return
        local = os.path.join(self.user_data_dir, 'export_ready.imlsave')
        self._pending_export_model = self.model
        self._pending_export_local = local
        self._pick_document('save')

    def _ensure_catalog(self):
        if self.catalog_model is not None: return
        try:
            self.catalog_model = core.SaveModel().load_data(core._template_data_from_embedded(), path=None, is_gzip=True)
            self.teams, self.catalog_players = core._world_catalog_from_model(self.catalog_model, '2026-07-01')
            self.players_by_club = {}
            for p in self.catalog_players:
                self.players_by_club.setdefault(p['club_key'], []).append(p)
            self.team_labels = ['%s | %s (ID:%s)' % (t['league'], t['name'], t['id']) for t in self.teams]
            self.team_by_label = dict(zip(self.team_labels, self.teams))
            self.club_labels = sorted(set('%s | %s' % (p['league'], p['club']) for p in self.catalog_players))
            self.player_by_club_label = {}
            for p in self.catalog_players:
                self.player_by_club_label.setdefault('%s | %s' % (p['league'], p['club']), []).append(p)
            self.status('世界数据库已载入：%d支球队 / %d名球员' % (len(self.teams), len(self.catalog_players)))
        except Exception as exc:
            self.toast('数据库读取失败', str(exc))

    def refresh_home(self):
        sc = self.screens['home']; sc.clear()
        if self.model is None:
            sc.add_label('欢迎使用 73ML SaveEditor Mobile', 18, (0.45,0.78,1,1), 44)
            sc.add_label('打开已有 .imlsave 存档，或直接创建全新生涯。', 14, height=45)
            sc.add_button('打开本地存档', self.open_save)
            sc.add_button('手动创建全新存档', lambda: self.go('create'))
            return
        s = self.model.inspect_summary()
        sc.add_label('%s · 球队ID %s' % (s.get('summary_team') or s.get('world_team') or '当前球队', s.get('team_id')), 18, (0.45,0.78,1,1), 42)
        for k,v in [('存档格式',s.get('format')),('Schema',s.get('schema')),('赛季 / 日期','%s / %s'%(s.get('season'),s.get('date'))),('球员',s.get('players')),('教练卡',s.get('coaches')),('阵容槽位',s.get('squads')),('培养记录',s.get('careerplan')),('世界球员库',s.get('world_players')),('转会资金（欧元）',s.get('transfer_funds')),('经理钱包',s.get('wallet'))]:
            sc.add_label('%s：%s'%(k,v), 14, height=30)
        sc.add_button('手动创建新存档', lambda: self.go('create'))
        sc.add_button('球员编辑', lambda: self.go('players'))
        sc.add_button('另存为 / 导出', self.save_save)

    def refresh_players(self):
        sc=self.screens['players']; sc.clear()
        if not self.model: sc.add_label('请先打开或创建存档'); return
        players=self.model.players()
        search=sc.add_field('搜索球员姓名 / 位置 / 球衣号')
        selected_label=_label('已选 0 人',12,(0.45,0.8,0.6,1),height=28); sc.body.add_widget(selected_label)
        listbox=GridLayout(cols=1, spacing=dp(3), size_hint_y=None); listbox.bind(minimum_height=listbox.setter('height'))
        scroll=ScrollView(size_hint_y=None,height=dp(360)); scroll.add_widget(listbox); sc.body.add_widget(scroll)
        def render(*_):
            listbox.clear_widgets(); q=search.text.casefold(); count=0
            for p in players:
                hay='%s %s %s'%(p['name'],p['pos'],p['shirt'])
                if q and q not in hay.casefold(): continue
                row=BoxLayout(size_hint_y=None,height=dp(42),spacing=dp(4))
                cb=CheckBox(size_hint_x=None,width=dp(42)); cb.active=p['index'] in self.player_selection
                cb.bind(active=lambda _,v,i=p['index']: self._toggle_player(i,v,selected_label))
                row.add_widget(cb); row.add_widget(_label('%s  %s  OVR:%s  CA:%s'%(p['name'],p['pos'],p['ovr'],p['ca']),12,height=40))
                listbox.add_widget(row); count+=1
                if count>=500: break
            selected_label.text='已选 %d 人 · 当前显示 %d 人（最多显示500条，请搜索筛选）'%(len(self.player_selection),count)
        search.bind(text=render); render()
        sc.add_button('全选当前筛选结果',lambda:self._select_filtered(players,search.text,True,render))
        sc.add_button('清空选择',lambda:(self.player_selection.clear(),render()))
        sc.add_button('编辑选中球员能力',self.edit_current_abilities)
        sc.add_button('26项基础能力最大化',lambda:self.player_action('attributes'))
        sc.add_button('总评 / CA / PA最大化',lambda:self.player_action('ratings'))
        sc.add_button('等级升至个人上限',lambda:self.player_action('level'))
        sc.add_button('补齐已识别技巧',lambda:self.player_action('skills'))
        sc.add_button('13个位置全部精通',lambda:self.player_action('positions'))
        sc.add_button('全队一键强化',self.full_team_boost)

    def _toggle_player(self, idx, active, label=None):
        if active:self.player_selection.add(idx)
        else:self.player_selection.discard(idx)
        if label:label.text='已选 %d 人'%len(self.player_selection)

    def _select_filtered(self, players, query, value, render):
        q=query.casefold()
        for p in players:
            if not q or q in ('%s %s %s'%(p['name'],p['pos'],p['shirt'])).casefold():
                if value:self.player_selection.add(p['index'])
                else:self.player_selection.discard(p['index'])
        render()

    def player_action(self, action):
        if not self.model or not self.player_selection:self.toast('未选择球员','请先勾选球员。');return
        ix=sorted(self.player_selection)
        funcs={'attributes':lambda:self.model.max_player_attributes(player_indexes=ix),'ratings':lambda:self.model.max_player_ratings(player_indexes=ix),'level':lambda:self.model.level_to_current_cap(player_indexes=ix),'skills':lambda:self.model.add_all_skills(player_indexes=ix)+self.model.add_all_additional_skill_ids(player_indexes=ix),'positions':lambda:self.model.max_player_positions(player_indexes=ix)}
        try:
            n=self.model.apply('球员批量强化：'+action,funcs[action]); self.status('已修改 %d 项'%n); self.refresh_players()
        except Exception as e:self.toast('修改失败',str(e))

    def full_team_boost(self):
        if not self.model:return
        try:
            def work():
                return self.model.max_player_attributes()+self.model.max_player_ratings()+self.model.level_to_current_cap()+self.model.add_all_skills()+self.model.add_all_additional_skill_ids()+self.model.max_player_positions()
            n=self.model.apply('全队一键强化',work); self.status('全队强化完成：%d项'%n); self.refresh_players()
        except Exception as e:self.toast('强化失败',str(e))

    def edit_current_abilities(self):
        if not self.model or not self.player_selection:self.toast('未选择球员','请先勾选一名或多名球员。');return
        selected=[p for p in self.model.players() if p['index'] in self.player_selection]
        self.ability_popup(selected, creation=False)

    def ability_popup(self, selected, creation=True):
        if not selected:return
        first=selected[0]
        data=first.get('data') if not creation else first
        params=(data.get('parameters') or []) if isinstance(data,dict) else []
        ca_doc=(data.get('_iml_ca') or {}) if isinstance(data,dict) else {}
        ovr=(data.get('_overall') if isinstance(data,dict) else first.get('ovr')) or first.get('ovr') or 60
        ca=(ca_doc.get('ca') if ca_doc else first.get('ca')) or first.get('ca') or 100
        pa=(ca_doc.get('pa') if ca_doc else first.get('pa')) or first.get('pa') or max(ca,120)
        content=BoxLayout(orientation='vertical',spacing=dp(6),padding=dp(8))
        content.add_widget(_label('编辑 %d 名球员（批量应用相同数值）'%len(selected),14,height=32))
        scroll=ScrollView(); form=GridLayout(cols=2,spacing=dp(5),size_hint_y=None);form.bind(minimum_height=form.setter('height'))
        inputs={}
        def add(name,value):
            form.add_widget(_label(name,12,height=38)); w=_field(name,value,height=38,input_filter='int');form.add_widget(w);inputs[name]=w
        add('OVR',ovr);add('CA',ca);add('PA',pa)
        for idx in core.STAT_INDEXES:add('%s [%d]'%(core.STAT_NAMES[idx],idx),params[idx] if idx<len(params) else ovr)
        for i,pos in enumerate(core.POSITIONS,1):add('位置熟练度 '+core.POSITION_CN[pos],params[i] if i<len(params) else (2 if pos==first.get('pos') else 0))
        scroll.add_widget(form);content.add_widget(scroll)
        actions=BoxLayout(size_hint_y=None,height=dp(44),spacing=dp(5))
        popup=Popup(title='球员能力编辑',content=content,size_hint=(.96,.92),auto_dismiss=False)
        def apply(*_):
            try:
                o=int(inputs['OVR'].text);c=int(inputs['CA'].text);p=int(inputs['PA'].text)
                if not 1<=o<=99 or not 1<=c<=200 or not c<=p<=200:raise ValueError('OVR 1–99；CA 1–200；PA 不低于 CA 且不超过200')
                attrs={idx:int(inputs['%s [%d]'%(core.STAT_NAMES[idx],idx)].text) for idx in core.STAT_INDEXES}
                positions=[int(inputs['位置熟练度 '+core.POSITION_CN[pos]].text) for pos in core.POSITIONS]
                if any(v<1 or v>127 for v in attrs.values()):raise ValueError('基础能力必须为1–127')
                if any(v<0 or v>2 for v in positions):raise ValueError('位置熟练度必须为0–2')
                if creation:
                    for x in selected:
                        x.update({'ovr':o,'ca':c,'pa':p,'attributes':{str(k):v for k,v in attrs.items()},'position_levels':positions})
                else:
                    by_index={x['index']:x for x in selected}
                    def mutate():
                        changed=0
                        for idx in by_index:
                            pl=by_index[idx]['data']; ps=pl['parameters']
                            for k,v in attrs.items():ps[k]=v;changed+=1
                            for i,v in enumerate(positions,1):ps[i]=v;changed+=1
                            pl['_overall']=o;pl.setdefault('_iml_ca',{})['ca']=c;pl['_iml_ca']['pa']=p
                            base=pl.get('_careerplan_base_parameters')
                            if isinstance(base,list):
                                for k,v in attrs.items():
                                    if k<len(base):base[k]=v
                                for i,v in enumerate(positions,1):
                                    if i<len(base):base[i]=v
                        return changed
                    n=self.model.apply('手动修改球员能力',mutate);self.status('能力已更新 %d 项'%n);self.refresh_players()
                popup.dismiss()
            except Exception as e:self.toast('数值错误',str(e))
        actions.add_widget(_button('26项能力设为OVR',lambda:[inputs['%s [%d]'%(core.STAT_NAMES[i],i)].__setattr__('text',inputs['OVR'].text) for i in core.STAT_INDEXES],40))
        actions.add_widget(_button('应用',apply,40));content.add_widget(actions);popup.open()

    def refresh_create(self):
        sc=self.screens['create'];sc.clear();self._ensure_catalog()
        if not self.teams:return
        sc.add_label('全新生涯 · 从内置世界数据库选择球队与球员',14,(0.4,0.8,1,1),40)
        sc.add_label('当前数据库：%d支球队 / %d名球员'%(len(self.teams),len(self.catalog_players)),12,height=28)
        sc.add_label('01 · 球队与生涯信息',15,ACCENT,34)
        default=self.team_labels[0]
        self.create_team_spinner=sc.add_spinner(self.team_labels,default,self._set_create_team,label='选择联赛与球队')
        self.create_team=self.team_by_label[default]
        self.manager_field=sc.add_field('经理姓名','我的教练')
        self.season_field=sc.add_field('赛季编号','1',input_filter='int')
        self.date_field=sc.add_field('开档日期 YYYY-MM-DD','2026-07-01')
        self.budget_field=sc.add_field('转会资金（百万欧元）','100')
        self.wallet_field=sc.add_field('经理钱包（欧元）','1000000',input_filter='int')
        self.rating_field=sc.add_field('经理能力 0–99','70',input_filter='int')
        self.include_default=CheckBox(active=False,size_hint_y=None,height=dp(40),color=ACCENT);row=BoxLayout(size_hint_y=None,height=dp(40));row.add_widget(self.include_default);row.add_widget(_label('同时加入所选球队默认阵容',12,height=38));sc.body.add_widget(row)
        sc.add_label('02 · 选择世界球员',15,ACCENT,34)
        self.club_spinner=sc.add_spinner(self.club_labels,self.club_labels[0],self._set_create_club,label='选择球员所属俱乐部')
        self.create_search=sc.add_field('搜索当前俱乐部球员','')
        self.create_search.bind(text=lambda *_:self._render_create_players())
        self.selected_count=_label('已选 0 人',12,(0.4,0.8,0.6,1),height=28);sc.body.add_widget(self.selected_count)
        sc.add_button('勾选 / 取消当前俱乐部全部球员',self.toggle_current_club)
        self.create_player_list=GridLayout(cols=1,spacing=dp(2),size_hint_y=None);self.create_player_list.bind(minimum_height=self.create_player_list.setter('height'))
        list_scroll=ScrollView(size_hint_y=None,height=dp(330));list_scroll.add_widget(self.create_player_list);sc.body.add_widget(list_scroll)
        sc.add_label('03 · 自定义球员（可选）',15,ACCENT,34)
        self.custom_players_field=sc.add_field('每行填写：姓名,位置,年龄,总评,CA,PA,号码','',multiline=True,height=110)
        sc.add_button('创建存档并导出 .imlsave',self.create_save)
        self._render_create_players()

    def _set_create_team(self,label):self.create_team=self.team_by_label.get(label)
    def _set_create_club(self,label):self.current_club_label=label;self._render_create_players()
    def _render_create_players(self):
        if not hasattr(self,'create_player_list'):return
        self.current_club_label=getattr(self,'current_club_label',self.club_labels[0] if self.club_labels else '')
        if hasattr(self,'club_spinner') and self.club_spinner.text in self.club_labels:self.current_club_label=self.club_spinner.text
        self.create_player_list.clear_widgets();items=self.player_by_club_label.get(self.current_club_label,[]);q=self.create_search.text.casefold() if hasattr(self,'create_search') else ''
        shown=0
        for p in items:
            if q and q not in p['name'].casefold() and q not in p['pos'].casefold():continue
            key=p['key'];row=BoxLayout(size_hint_y=None,height=dp(42),spacing=dp(3));cb=CheckBox(size_hint_x=None,width=dp(42),active=key in self.selected_world);cb.bind(active=lambda _,v,k=key,x=p:self._select_world(k,x,v));row.add_widget(cb);row.add_widget(_label('%s · %s · OVR %s'%(p['name'],p['pos'],p['ovr']),12,height=40));row.add_widget(_button('能力',lambda x=p:self.edit_world_player(x),40));self.create_player_list.add_widget(row);shown+=1
            if shown>=300:break
        if hasattr(self,'selected_count'):self.selected_count.text='已选世界球员 %d 人 · 当前显示 %d 人'%(len(self.selected_world),shown)

    def edit_world_player(self, player):
        key = player['key']
        if key not in self.selected_world:
            self.selected_world[key] = dict(player)
            self._render_create_players()
        self.ability_popup([self.selected_world[key]], True)

    def _select_world(self,key,player,active):
        if active:self.selected_world[key]=dict(player)
        else:self.selected_world.pop(key,None)
        self._render_create_players()
    def toggle_current_club(self):
        items=self.player_by_club_label.get(self.current_club_label,[]);keys=[p['key'] for p in items]
        if keys and all(k in self.selected_world for k in keys):
            for k in keys:self.selected_world.pop(k,None)
        else:
            for p in items:self.selected_world[p['key']]=dict(p)
        self._render_create_players()

    def create_save(self):
        try:
            if not self.create_team:raise ValueError('请选择创建球队')
            custom=core._parse_custom_player_lines(self.custom_players_field.text,'2026-07-01')
            config={'team_id':self.create_team['id'],'team_doc_name':self.create_team['doc'],'league_id':self.create_team['league_id'],'manager_name':self.manager_field.text,'season':int(self.season_field.text or '1'),'date':self.date_field.text,'budget_million':float(self.budget_field.text or '100'),'wallet_eur':int(self.wallet_field.text or '0'),'manager_rating':int(self.rating_field.text or '70'),'selected_world_players':list(self.selected_world.values()),'include_default_roster':self.include_default.active,'custom_players':custom,'custom_only':not self.include_default.active}
            model=core.build_new_save_model(config)
            if len(model.players())<11:raise ValueError('创建后的阵容不足11人')
            local=os.path.join(self.user_data_dir,'new_career.imlsave');model.save(local)
            self.model=core.SaveModel().load(local);self.player_selection.clear()
            self.status('新存档创建成功：%d名球员，等待导出'%len(self.model.players()))
            self._pending_export_model=self.model;self._pending_export_local=os.path.join(self.user_data_dir,'new_career_export.imlsave');self._pick_document('save')
        except Exception as e:self.toast('创建失败',str(e))

    def refresh_skills(self):
        sc=self.screens['skills'];sc.clear()
        if not self.model:sc.add_label('请先打开存档');return
        sc.add_label('选中球员：%d 人'%len(self.player_selection))
        inp=sc.add_field('输入技巧ID，英文逗号分隔',','.join(core.KNOWN_SKILLS))
        sc.add_button('将输入技巧添加到选中球员',lambda:self._apply_skills(inp.text,True))
        sc.add_button('将输入技巧替换选中球员技巧',lambda:self._apply_skills(inp.text,False))
        ids=sc.add_field('附加技巧数字ID，逗号分隔','')
        sc.add_button('应用附加技巧ID',lambda:self._apply_additional(ids.text))
        sc.add_button('添加全部已识别技巧',lambda:self.player_action('skills'))
        sc.add_label('技巧编辑使用原版字段：_skills 与 additional_skill_id 分开处理。',12,height=48)
    def _apply_skills(self,text,add):
        try:
            names=[x.strip() for x in text.split(',') if x.strip()]
            n=self.model.apply('技巧编辑',lambda:self.model.edit_player_skills(sorted(self.player_selection),names,add=add));self.status('技巧字段修改 %d 项'%n)
        except Exception as e:self.toast('技巧修改失败',str(e))
    def _apply_additional(self,text):
        try:
            ids=[int(x.strip()) for x in text.split(',') if x.strip()]
            self.model.apply('附加技巧ID编辑',lambda:self.model.set_additional_skill_ids(sorted(self.player_selection),ids));self.status('附加技巧ID已更新')
        except Exception as e:self.toast('附加ID错误',str(e))

    def refresh_signing(self):
        sc=self.screens['signing'];sc.clear()
        if not self.model:sc.add_label('请先打开存档');return
        pool=self.model.transfer_pool();search=sc.add_field('搜索可签约球员','');selected={}
        summary=_label('候选 %d 人'%len(pool),12,height=28);sc.body.add_widget(summary)
        holder=GridLayout(cols=1,spacing=dp(2),size_hint_y=None);holder.bind(minimum_height=holder.setter('height'));sv=ScrollView(size_hint_y=None,height=dp(350));sv.add_widget(holder);sc.body.add_widget(sv)
        def render(*_):
            holder.clear_widgets();q=search.text.casefold();n=0
            for p in pool:
                if q and q not in ('%s %s %s'%(p['name'],p['club'],p['league'])).casefold():continue
                row=BoxLayout(size_hint_y=None,height=dp(40));cb=CheckBox(size_hint_x=None,width=dp(42));cb.bind(active=lambda _,v,k=p['card']:selected.__setitem__(k,v));row.add_widget(cb);row.add_widget(_label('%s · %s · OVR %s'%(p['name'],p['club'],p['ovr']),12,height=38));holder.add_widget(row);n+=1
                if n>=250:break
            summary.text='候选 %d 人 · 显示 %d 人'%(len(pool),n)
        search.bind(text=render);render()
        fee=sc.add_field('单人转会费（百万欧元）','0');years=sc.add_field('合同年限（1–10）','3',input_filter='int');wage=sc.add_field('周薪（欧元，可留空）','')
        mode=sc.add_spinner(['real','max'],'real',label='球员能力模式')
        skills_mode=sc.add_spinner(['template','all','empty'],'template',label='技巧设置模式')
        squads=self.model.squads();squad_labels=['%d | %s'%(i,(row[1] or {}).get('name','阵容槽位')) for i,row in enumerate(squads)];squad_spinner=sc.add_spinner(squad_labels,squad_labels[self.model.signing_squad_index() or 0] if squad_labels else '无阵容',label='加入阵容槽位')
        sc.add_button('签入勾选球员',lambda:self._sign_players(pool,selected,fee.text,years.text,wage.text,mode.text,skills_mode.text,squad_spinner.text,squad_labels))
    def _sign_players(self,pool,selected,fee,years,wage,mode,skills_mode,squad_label,squad_labels):
        try:
            chosen=[p for p in pool if selected.get(p['card'])]
            if not chosen:raise ValueError('请勾选球员')
            squad_index=squad_labels.index(squad_label) if squad_label in squad_labels else self.model.signing_squad_index()
            wage_value=int(wage) if str(wage).strip() else None
            n=self.model.apply('签入球员',lambda:len(self.model.sign_players(chosen,mode=mode,years=int(years or 3),wage=wage_value,fee_million=float(fee or 0),squad_index=squad_index,skills_mode=skills_mode)))
            self.status('成功签入 %d 人'%n);self.refresh_home()
        except Exception as e:self.toast('签约失败',str(e))

    def refresh_finance(self):
        sc=self.screens['finance'];sc.clear()
        if not self.model:sc.add_label('请先打开存档');return
        finance=self.model.finance_doc(create=False) or {};manager=self.model.manager() or {}
        funds=sc.add_field('转会资金（欧元）',core.format_amount(self.model.transfer_funds_eur() or 0));wallet=sc.add_field('经理钱包（欧元）',core.format_amount((manager.get('wallet') or {}).get('balance_eur') or 0));wage=sc.add_field('工资预算（欧元/周）',core.format_amount(self.model.wage_alloc_eur() or 0))
        sc.add_button('应用财务修改',lambda:self._apply_finance(funds.text,wage.text,wallet.text))
        sc.add_button('经理钱包最大化',lambda:self._max_wallet())
        sc.add_label('工资预算字段仅在存档结构支持时写入；不会伪造原存档中不存在的可选字段。',12,height=50)
    def _apply_finance(self,f,w,wallet):
        try:
            fe=core.unscaled_amount(f,1,'转会资金');we=core.unscaled_amount(w,1,'工资预算');wa=int(wallet)
            n=self.model.apply('财务修改',lambda:self.model.set_team_finance(transfer_funds_eur=fe,wage_alloc_eur=we,wallet_eur=wa));self.status('财务修改完成：%d项'%n);self.refresh_finance()
        except Exception as e:self.toast('财务错误',str(e))
    def _max_wallet(self):
        try:self.model.apply('经理钱包最大化',lambda:self.model.set_team_finance(wallet_eur=999999999999));self.refresh_finance()
        except Exception as e:self.toast('钱包修改失败',str(e))

    def refresh_season(self):
        sc=self.screens['season'];sc.clear()
        if not self.model:sc.add_label('请先打开存档');return
        s=self.model.summary
        points=sc.add_field('联赛积分',s.get('points',0),input_filter='int');rank=sc.add_field('联赛排名',s.get('rank',1),input_filter='int');won=sc.add_field('胜场',s.get('won',0),input_filter='int');drawn=sc.add_field('平场',s.get('drawn',0),input_filter='int');lost=sc.add_field('负场',s.get('lost',0),input_filter='int')
        sc.add_button('应用赛季积分',lambda:self._apply_points(points.text,rank.text,won.text,drawn.text,lost.text))
        sc.add_label('赛季荣誉',15,(0.45,0.78,1,1),35)
        champion=sc.add_field('冠军球队名称',s.get('team_name',''));trophies=sc.add_field('奖杯名称（逗号分隔）','联赛冠军');gf=sc.add_field('进球数','0',input_filter='int');ga=sc.add_field('失球数','0',input_filter='int')
        sc.add_button('记录本赛季冠军及奖杯',lambda:self._apply_honors(champion.text,trophies.text,gf.text,ga.text,points.text,rank.text,won.text,drawn.text,lost.text))
    def _apply_points(self,p,r,w,d,l):
        try:self.model.apply('赛季积分',lambda:self.model.set_season_points(int(p),int(r),int(w),int(d),int(l)));self.status('赛季积分已更新')
        except Exception as e:self.toast('积分修改失败',str(e))
    def _apply_honors(self,name,trophies,gf,ga,p,r,w,d,l):
        try:self.model.apply('赛季荣誉',lambda:self.model.set_season_honors(rank=int(r),points=int(p),won=int(w),drawn=int(d),lost=int(l),gf=int(gf),ga=int(ga),champion=True,champion_name=name,trophies=[x.strip() for x in trophies.split(',') if x.strip()],top4=True));self.status('赛季荣誉已记录')
        except Exception as e:self.toast('荣誉修改失败',str(e))

    def refresh_coaches(self):
        sc=self.screens['coaches'];sc.clear()
        if not self.model:sc.add_label('请先打开存档');return
        coaches=self.model.coaches();sc.add_label('当前存档教练卡：%d张'%len(coaches))
        sc.add_button('当前教练卡战术全部设为99',lambda:self._max_coaches(False))
        sc.add_button('全部教练卡战术设为99',lambda:self._max_coaches(True))
        sc.add_button('经理四项能力设为90',self._max_manager)
        for i,row in enumerate(coaches[:200]):sc.add_label('教练卡 #%d · %s'%(i,core.preview(row,160)),11,height=40)
    def _max_manager(self):
        try:n=self.model.apply('经理能力设为90',lambda:self.model.max_manager_attributes(90));self.status('经理能力修改 %d 项'%n)
        except Exception as e:self.toast('经理修改失败',str(e))
    def _max_coaches(self,all_cards):
        try:n=self.model.apply('教练战术最大化',lambda:self.model.max_coach_tactics(all_cards=all_cards,target=99));self.status('教练战术修改 %d 项'%n)
        except Exception as e:self.toast('教练修改失败',str(e))
    def refresh_squads(self):
        sc=self.screens['squads'];sc.clear()
        if not self.model:sc.add_label('请先打开存档');return
        for i,(_,obj) in enumerate(self.model.squads()):
            refs=((obj.get('squad_data') or {}).get('player_list') or []);sc.add_label('阵容槽位 %d · %s · %d人'%(i,obj.get('name','未命名'),len(refs)),14,height=36);sc.add_label(core.preview(obj,240),10,height=60)
        sc.add_button('打开高级字段编辑器',lambda:self.go('advanced'))
    def refresh_career(self):
        sc=self.screens['career'];sc.clear()
        if not self.model:sc.add_label('请先打开存档');return
        rows=(self.model.data.get('tables',{}).get('careerplan') or {}).get('rows',[]);sc.add_label('生涯培养记录：%d条'%len(rows));
        for i,row in enumerate(rows[:150]):sc.add_label('记录 #%d · %s'%(i,core.preview(row,180)),11,height=42)
        sc.add_button('高级字段编辑',lambda:self.go('advanced'))
    def refresh_agents(self):
        sc=self.screens['agents'];sc.clear()
        if not self.model:sc.add_label('请先打开存档');return
        agents=self.model.agents();sc.add_label('经纪人记录：%d条'%len(agents))
        for i,a in enumerate(agents[:150]):sc.add_label('记录 #%d · %s'%(i,core.preview(a,180)),11,height=42)
        sc.add_button('高级字段编辑',lambda:self.go('advanced'))
    def refresh_advanced(self):
        sc=self.screens['advanced'];sc.clear()
        if not self.model:sc.add_label('请先打开存档');return
        path=sc.add_field('字段路径，例如 meta.iml_coach_v1.wallet.balance_eur','')
        value=sc.add_field('JSON 值（字符串需加双引号）','',multiline=True,height=110)
        def load():
            try:value.text=json.dumps(self.model.get_path(path.text),ensure_ascii=False,indent=2)
            except Exception as e:self.toast('读取路径失败',str(e))
        def apply():
            try:v=json.loads(value.text);n=self.model.apply('高级字段修改：'+path.text,lambda:self.model.set_path(path.text,v));self.status('高级字段已修改：%d项'%n)
            except Exception as e:self.toast('字段修改失败',str(e))
        sc.add_button('读取字段',load);sc.add_button('应用字段修改',apply)
        sc.add_label('当前 META 字段',14,(0.45,0.78,1,1),32)
        for k in self.model.data.get('meta',{}).keys():sc.add_label('meta.'+k,11,height=27)
        sc.add_label('当前数据表',14,(0.45,0.78,1,1),32)
        for k,v in self.model.data.get('tables',{}).items():sc.add_label('tables.%s · %d行'%(k,len(v.get('rows',[]))),11,height=27)


if __name__ == '__main__':
    MobileEditor().run()