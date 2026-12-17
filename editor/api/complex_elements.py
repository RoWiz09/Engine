from __future__ import annotations

from typing import override

from .window_drawer import *
from .simple_elements import *
from .font import get_size
from pathlib import Path
import enum, subprocess
import cairosvg, io


class MenuBar(UiElement):
    can_claim_focus = True
    class MenuButton(UiElement):
        can_claim_focus = True
        def __init__(self, menu_name: str, **kwrds):
            width = get_size(menu_name, TextStyle.NORMAL, 12).x
            super().__init__(None, width + 15, 20, **kwrds)

            self.text = TextElement(None, menu_name, width + 15, 20)
            self.text.set_text_size(12).set_anchor("mm", TextRenderAnchor.middle_middle)

            self.elems = []

        def add_elem(self, ui_elem: UiElement):
            self.elems.append(ui_elem)

        def build_sprite(self):
            width, height = self.size
            if not self.focused:
                center = (77, 77, 78, 255)
            
            else:
                center = (107, 107, 108, 255)

            img = Image.new("RGBA", (int(width), int(height)))
            img_drawer = ImageDraw.Draw(img, "RGBA")
            img_drawer.rectangle((2, 2, width - 2, height - 2), fill=center)
            del img_drawer

            return img
    
        def draw(self, editor, pos):
            super().draw(editor, pos)
            self.text.draw(editor, pos)

        def handle_input(self, keycodes, mouse_buttons, input_handler):
            super().handle_input(keycodes, mouse_buttons, input_handler)
            if input_handler.get_mouse_button_up(mouse_buttons.LEFT):
                open_popup(self.rect.bottomleft).set_children(self.elems).register()

    class WindowButton(UiElement):
        class WindowButtonType(enum.StrEnum):
            MINIMIZE = ""
            MAXIMIZE = "window-maximize-symbolic"
            RESTORE = "window-restore-symbolic"
            CLOSE = "window-close-symbolic"

        def __init__(self, button_type: WindowButtonType, **kwrds):
            self.button_type = button_type
            self.base_data = None

            self.hovered = False; self.last_hovered = False

            super().__init__(None, 20, 20, **kwrds)

        def draw(self, editor, pos):
            if self.hovered != self.last_hovered:
                self.last_hovered = self.hovered
                self.sprite = self.build_sprite()
                self.rebuild_texture()
                
            return super().draw(editor, pos)

        def build_sprite(self):                    
            if self.base_data is None:
                svg_path = self.find_icon_file(self.button_type)
                if svg_path is None:
                    modules.Logger("EDITOR").log_fatal("Cannot load the button sprite!")

                with open(svg_path, "r", encoding="utf-8") as f:
                    svg_data = f.read()

                self.base_data = svg_data

            svg_data = self.base_data.replace("#2e3436", "#7e7e7e" if not self.hovered else "#ebebeb")
            svg_data = svg_data.replace("#2e3434", "#7e7e7e" if not self.hovered else "#ebebeb")
            png_bytes = cairosvg.svg2png(
                bytestring=svg_data.encode("utf-8"),
                output_width=20,
                output_height=20,
            )
            return Image.open(io.BytesIO(png_bytes))

        def get_active_icon_theme(self):
            try:
                out = subprocess.check_output(
                    ["gsettings", "get", "org.gnome.desktop.interface", "icon-theme"],
                    stderr=subprocess.DEVNULL,
                )
                return out.decode().strip().strip("'")
            except Exception:
                return "Adwaita"
 
        def find_icon_file(self, icon_name, theme_name=None):
            if not theme_name:
                theme_name = self.get_active_icon_theme()

            search_bases = [
                Path.home() / ".icons",
                Path.home() / ".local/share/icons",
                Path("/usr/share/icons"),
            ]

            # Check active theme first, then standard fallbacks
            themes_to_check = [theme_name, "Adwaita", "hicolor"]

            for theme in themes_to_check:
                for base in search_bases:
                    theme_dir:Path = base / theme
                    if theme_dir.exists():
                        # Search for .svg or .png matches
                        for ext in (".svg", ".png"):
                            matches = list(theme_dir.rglob(f"{icon_name}{ext}"))
                            if matches:
                                return str(matches[0])
            return None

        def handle_input(self, keycodes, mouse_buttons, input_handler):
            if input_handler.get_mouse_button_down(mouse_buttons.LEFT):
                if self.button_type == self.WindowButtonType.CLOSE:
                    glfw.set_window_should_close(glfw.get_current_context(), 1)
                elif self.button_type == self.WindowButtonType.MAXIMIZE:
                    glfw.maximize_window(glfw.get_current_context())
                elif self.button_type == self.WindowButtonType.RESTORE:
                    glfw.restore_window(glfw.get_current_context())
                elif self.button_type == self.WindowButtonType.MINIMIZE:
                    glfw.iconify_window(glfw.get_current_context())

    def __init__(self, parent, **kwrds):
        super().__init__(parent, 100, 20, **kwrds)

        self.window_label = TextElement(None, "GhostEditor", 75, 20)
        self.window_label.pos_offset.x = 5
        self.window_label.set_anchor("lm", TextRenderAnchor.middle_left)

        self.menus: dict[str, __class__.MenuButton] = {}
        self.input = modules.input_handler()

        self.close_button = self.WindowButton(self.WindowButton.WindowButtonType.CLOSE)
        self.maximize_button = self.WindowButton(self.WindowButton.WindowButtonType.MAXIMIZE)
        self.restore_button = self.WindowButton(self.WindowButton.WindowButtonType.RESTORE)

    def clear_menus(self):
        self.menus = {}

    def add_menu(self, menu_name: str):
        self.menus[menu_name] = __class__.MenuButton(menu_name)

    def add_to_menu(self, menu_name: str, elem: UiElement):
        if not issubclass(type(elem), UiElement):
            modules.logger("EDITOR").log_warning(
                f"Cannot add {type(elem).__name__} to a menu, as it's not a valid UI Element!")
            return 
        
        self.menus[menu_name].add_elem(elem)

    def lose_focus(self):
        self.close_button.hovered = False
        self.maximize_button.hovered = False

    def build_sprite(self):
        fill = (77, 77, 78, 255)
        edge = (107, 107, 107, 255)
        img = Image.new("RGBA", (int(self.size.x), 20), fill)
        draw = ImageDraw.Draw(img, "RGBA")
        draw.line((0, 0, int(self.size.x), 0), edge, 2)
        draw.line((80, 0, 80, self.size.y), edge, 2)
        return img

    def draw(self, editor, pos):
        if self.size[0] != editor.size()[0]:
            self.resize(glm.vec2(editor.size()[0], 20))
        super().draw(editor, pos)

        self.window_label.draw(editor, pos)
        pos.x += self.window_label.size.x + 10

        for menu in self.menus.values():
            menu.draw(editor, pos)
            pos.x += menu.size.x + 5

        pos.x = editor.size()[0] - self.close_button.size.x
        self.close_button.draw(editor, pos)
        pos.x -= self.maximize_button.size.x + 5

        if not glfw.get_window_attrib(editor.window, glfw.MAXIMIZED):
            self.maximize_button.draw(editor, pos)
        else:
            self.restore_button.draw(editor, pos)

    def handle_input(self, keycodes, mouse_buttons, input_handler):
        super().handle_input(keycodes, mouse_buttons, input_handler)
        if self.close_button.rect.collide_point(glm.vec2(input_handler.mouse_pos)):
            self.close_button.hovered = True
            self.close_button.handle_input(keycodes, mouse_buttons, input_handler)
        else:
            self.close_button.hovered = False

        if not glfw.get_window_attrib(glfw.get_current_context(), glfw.MAXIMIZED):
            max_button = self.maximize_button
        else:
            max_button = self.restore_button
            
        if max_button.rect.collide_point(glm.vec2(input_handler.mouse_pos)):
            max_button.hovered = True
            max_button.handle_input(keycodes, mouse_buttons, input_handler)
        else:
            max_button.hovered = False

        for elem in self.menus.values():
            if elem.rect.collide_point(glm.vec2(input_handler.mouse_pos)):
                elem.handle_input(keycodes, mouse_buttons, input_handler)

class ListView(UiElement):
    can_claim_focus = True
    class ListElement(UiElement):
        def __init__(self, parent: ListView, value: str, idx: int, **kwargs):
            self.selected = False
            width = parent.size.x - parent.padding.x * 2
            height = 20

            super().__init__(parent, width, height, **kwargs)
            self.__val = ListValue(value, idx)
            self.__label = TextElement(None, self.__val.val, width, height)
            self.was_focused = False
        
        def draw(self, editor, pos):
            if self.rect.pos != pos:
                self.rect.move_to(glm.vec2(*pos))

            if self.focused != self.was_focused:
                self.sprite = self.build_sprite()
                self.rebuild_texture()
                self.was_focused = self.focused

            super().draw(editor, pos)
            self.__label.draw(editor, pos)

        def build_sprite(self):
            if self.focused or self.selected:
                col = (69, 73, 78)
            else:
                col = (58, 61, 65)

            img = Image.new("RGBA", (int(self.rect.size.x), int(self.rect.size.y)), (0, 0, 0, 0))
            ImageDraw.Draw(img, "RGBA").rounded_rectangle(
                (0, 0, int(self.rect.size.x), int(self.rect.size.y)), radius=7, outline=col, width=2)
            
            return img

        @property
        def value(self):
            return self.__val

        def resize(self, size, rebuild_sprite = True):
            super().resize(size, rebuild_sprite)
            self.__label.resize(size, rebuild_sprite)

        def handle_input(self, keycodes, mouse_buttons, input_handler):
            super().handle_input(keycodes, mouse_buttons, input_handler)
            self.selected = input_handler.get_mouse_button_up(mouse_buttons.LEFT)
            return self.selected

    def __init__(self, parent, width, height, values: list[str] = [], **kwargs):
        super().__init__(parent, width, height, **kwargs)
        self.padding = glm.vec2(5, 5)

        self.__values = values
        self.ui_elements: list[__class__.ListElement] = []
        self.rebuild_elements()

        self.select_item_callback = None

        self.focused_elem: __class__.ListElement = None
        self.selected_elem: __class__.ListElement = None

        self.was_focused = False
    
    def resize(self, size, rebuild_sprite = True):
        super().resize(size, rebuild_sprite)
        for elem in self.ui_elements:
            elem.resize(glm.vec2(self.size.x - self.padding.x * 2, elem.size.y))

    def extend_values(self, new_vals: list[str]):
        self.__values.extend(new_vals)

    def set_values(self, vals: list[str]):
        self.__values = vals

    def rebuild_elements(self):
        self.focused_elem = None
        self.ui_elements.clear()
        for idx, elem in enumerate(self.__values):
            self.ListElement(self, elem, idx)

    def build_sprite(self):
        if self.focused:
            col = (69, 73, 78)
        else:
            col = (58, 61, 65)

        img = Image.new("RGBA", (int(self.rect.size.x), int(self.rect.size.y)), (0, 0, 0, 0))
        ImageDraw.Draw(img, "RGBA").rounded_rectangle(
            (0, 0, int(self.rect.size.x), int(self.rect.size.y)), radius=7, outline=col, width=2)
        
        return img
    
    def focus(self):
        return super().focus()
    
    def draw(self, editor, pos):
        if self.focused != self.was_focused:
            self.sprite = self.build_sprite()
            self.rebuild_texture()
            self.was_focused = self.focused

        gl.glStencilOp(gl.GL_KEEP, gl.GL_KEEP, gl.GL_REPLACE)
        gl.glStencilFunc(gl.GL_ALWAYS, 2, 0xFF)

        super().draw(editor, pos)

        gl.glStencilFunc(gl.GL_EQUAL, 2, 0xFF)
        gl.glStencilOp(gl.GL_KEEP, gl.GL_KEEP, gl.GL_KEEP)

        pos_ = pos + self.padding
        for elem in self.ui_elements:
            elem.draw(editor, pos_)
            pos_.y += elem.get_height()

        gl.glDisable(gl.GL_STENCIL_TEST)
        # super().draw(editor, pos)

    def lose_focus(self):
        if self.focused_elem:
            self.focused_elem.lose_focus()
            self.focused_elem = None

        return super().lose_focus()

    def handle_input(self, keycodes, mouse_buttons, input_handler):
        super().handle_input(keycodes, mouse_buttons, input_handler)
        if self.focused_elem:
            if not self.focused_elem.rect.collide_point(glm.vec2(*input_handler.mouse_pos)):
                self.focused_elem.lose_focus()
                self.focused_elem = None
                return

            if self.focused_elem.handle_input(keycodes, mouse_buttons, input_handler):
                if self.selected_elem:
                    self.selected_elem.selected = False
                self.selected_elem = self.focused_elem
                if self.select_item_callback:
                    self.select_item_callback(self.selected_elem.value)
            return

        for elem in self.ui_elements:
            if elem.rect.collide_point(glm.vec2(input_handler.mouse_pos)):
                self.focused_elem = elem
                elem.focus()

    def get_selected(self):
        if self.focused_elem and self.focused_elem.selected:
            return self.focused_elem.value

        return None

@dataclass
class ListValue:
    val: Any
    index: int

class LabeledCheckbox(UiElement):
    can_claim_focus = True

    def __init__(self, parent, width, height, label: str, state: bool = False, **kwrds):
        super().__init__(parent, width, height)

        self.label = TextElement(None, label.replace("_", " ").title(), width / 2, height, TextAttributes.TRUNCATED).set_anchor("lm", TextRenderAnchor.middle_left)
        self.label.old = True
        self.checkbox = Checkbox(None, state)

    @property
    def on_value_changed(self):
        return self.checkbox.on_value_changed
    @on_value_changed.setter
    def on_value_changed(self, val):
        self.checkbox.on_value_changed = val

    def resize(self, size, rebuild_sprite = True):
        super().resize(size, rebuild_sprite)
        self.label.resize(glm.vec2(size.x / 3, size.y))

    def draw(self, editor, pos):
        if self.rect.pos != pos:
            self.rect.move_to(glm.vec2(*pos))
            
        self.label.draw(editor, pos)
        self.checkbox.draw(editor, glm.vec2(self.rect.right - self.checkbox.size.x, self.rect.top))    
        
    def handle_input(self, keycodes, mouse_buttons, input_handler):
        if self.checkbox.rect.collide_point(glm.vec2(input_handler.mouse_pos)):
            self.checkbox.handle_input(keycodes, mouse_buttons, input_handler)
            self.checkbox.focus()

        else:
            self.checkbox.lose_focus()

class LabeledInput(UiElement):
    can_claim_focus = True
    
    def __init__(self, parent, width, height, label: str, starting: str = "", type_: type = str, **kwrds):
        super().__init__(parent, width, height)

        self.focused_elem: InputField = None
        self.ui_elements = []

        self.label = TextElement(None, label.replace("_", " ").title(), width / 2, height, TextAttributes.TRUNCATED).set_anchor("lm", TextRenderAnchor.middle_left)
        self.label.old = True
        self.input_field = InputField(self, width / 2 - 10, height, hint=label, starting_message=starting, type_=type_)
        if type_ == float:
            self.input_field.default_val = 0.0
        if type_ == int:
            self.input_field.default_val = 0

        del self.ui_elements

    @property
    def on_value_change(self):
        return self.input_field.on_value_change
    @on_value_change.setter
    def on_value_change(self, val):
        self.input_field.on_value_change = val

    @property
    def validate_command(self):
        return self.input_field.validate_command
    @validate_command.setter
    def validate_command(self, val):
        self.input_field.validate_command = val

    def resize(self, size, rebuild_sprite = True):
        super().resize(size, rebuild_sprite)

        self.label.resize(glm.vec2(size.x / 2, size.y))
        self.input_field.resize(glm.vec2(size.x / 2 - 10, size.y))

    def draw(self, editor, pos):
        if self.rect.pos != pos:
            self.rect.move_to(glm.vec2(*pos))
            
        self.label.draw(editor, pos)
        self.input_field.draw(editor, pos + glm.vec2(self.size.x - self.input_field.size.x, 0))

        if self.focused == False and self.input_field.focused:
            self.input_field.lose_focus()
            self.focused_elem = None
        
    def handle_input(self, keycodes, mouse_buttons, input_handler):
        super().handle_input(keycodes, mouse_buttons, input_handler)
        if self.input_field.rect.collide_point(glm.vec2(input_handler.mouse_pos)) and not self.focused_elem:
            self.focused_elem = self.input_field

        if self.focused_elem:
            self.hold_focus = self.input_field.hold_focus
            self.input_field.handle_input(keycodes, mouse_buttons, input_handler)
            self.input_field.focus()

    def get_value(self):
        return self.input_field.get_value()

class DropdownButton(UiElement):
    can_claim_focus = True

    def __init__(self, parent, width, base_height, text, **kwrds):
        super().__init__(parent, width, base_height, **kwrds)

        self.elems: list[UiElement] = []
        self.open = False

        self.__base_height = base_height

        self.label = TextButton(None, width - base_height, base_height, text)
        self.label.pos_offset = self.pos_offset
        self.dropdown = SimpleDropdown(None, base_height, base_height)
        def set_state(state):
            self.open = state

            if self.open:
                if self.auto_populate:
                    self.elems = self.auto_populate_func(self.label.edge_offset[0] + 10)
                    for elem in self.elems:
                        elem.resize(glm.vec2(self.size.x, self.__base_height))

                for elem in self.elems:
                    self.size.y += self.y_padding + elem.get_height()
            else:
                self.size.y = self.__base_height
                if self.auto_populate:
                    self.elems.clear()
            self.rect.size.y = self.size.y

        self.dropdown.open_callback += set_state

        self.focused_elem = None
        
        self.auto_populate = False
        self.auto_populate_func = None

        self.y_padding = 5

    def resize(self, size, rebuild_sprite = True):
        super().resize(size, rebuild_sprite)
        size.y = self.__base_height

        self.label.resize(size - glm.vec2(self.__base_height, 0), rebuild_sprite)
        self.dropdown.resize(glm.vec2(size.y), rebuild_sprite)

        for elem in self.elems:
            elem.resize(self.size, rebuild_sprite)

    def draw(self, editor, pos):
        if self.rect.pos != pos:
            self.rect.move_to(glm.vec2(*pos))

        if not self.open and self.elems != [] and self.auto_populate:
            self.focused_elem = None
            self.elems.clear()
             
        self.label.draw(editor, pos)
        self.dropdown.draw(editor, pos + glm.vec2(self.label.size.x, 0))

        if self.open:
            pos.y += self.__base_height + self.y_padding
            for elem in self.elems:
                elem.draw(editor, pos)
                pos.y += elem.get_height() + self.y_padding

    def lose_focus(self):
        super().lose_focus()

        if self.focused_elem:
            self.focused_elem.lose_focus()
            self.focused_elem = None

    def handle_input(self, keycodes, mouse_buttons, input_handler):
        super().handle_input(keycodes, mouse_buttons, input_handler)
        mouse_pos = glm.vec2(input_handler.get_cursor_pos())

        if self.label.rect.collide_point(mouse_pos) and self.focused_elem != self.label:
            if self.focused_elem:
                self.focused_elem.lose_focus()

            self.focused_elem = self.label
            self.focused_elem.focus()

        elif self.dropdown.rect.collide_point(mouse_pos) and self.focused_elem != self.dropdown:
            if self.focused_elem:
                self.focused_elem.lose_focus()

            self.focused_elem = self.dropdown
            self.focused_elem.focus()

        else:
            for elem in self.elems:
                if elem.rect.collide_point(mouse_pos):
                    if self.focused_elem and self.focused_elem != elem:
                        self.focused_elem.lose_focus()

                    self.focused_elem = elem
                    self.focused_elem.focus()

        if self.focused_elem:
            self.focused_elem.handle_input(keycodes, mouse_buttons, input_handler)

class LabeledVector3Input(UiElement):
    def __init__(self, parent, width, height, label: str, variable_ref: glm.vec3, **kwrds):
        super().__init__(parent, width, height, **kwrds)
        self.label = TextElement(self, label.replace("_", " ").title(), width / 2, height, TextAttributes.TRUNCATED)

    def draw(self, editor, pos):
        self.label.draw(editor, pos)
