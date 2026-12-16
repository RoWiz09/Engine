from __future__ import annotations

import OpenGL.GL as gl

from api.window_drawer import *
from api.simple_elements import *
from api.complex_elements import *

from api.font import TextStyle
from . import global_vars

from api.console import ConsoleLogger

from typing import TYPE_CHECKING
if TYPE_CHECKING:
	from ghost_engine.object import GameObject
	from ghost_engine.scripting.behavior import Behavior
	from ghost_engine.datatypes.engine_data_type import DataType

import sys, math
import asyncio

import colorama
from enum import Enum
from dataclasses import dataclass
from pathlib import Path
import os, subprocess
from pyglm import glm

from api.reload_behaviors import reload_behaviors

def is_inside_async_loop() -> bool:
    try:
        asyncio.get_running_loop()
        return True
    except RuntimeError:
        return False

class SceneView(EditorUiWindow):
	name = "Scene"
	def __init__(self):
		super().__init__()
		self.view = UiElement(self, 0, 0)
		self.view.resize_callback = self.view_resize_callback
		
		gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, global_vars.editor_window.scene_framebuffer)
		gl.glFramebufferTexture2D(gl.GL_READ_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, self.view.texture, 0)

		self.rbo = gl.glGenRenderbuffers(1)
		gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, self.rbo)
		gl.glRenderbufferStorage(gl.GL_RENDERBUFFER, gl.GL_DEPTH_COMPONENT24, math.floor(self.view.size.x), math.floor(self.view.size.y))
		gl.glFramebufferRenderbuffer(gl.GL_FRAMEBUFFER, gl.GL_DEPTH_ATTACHMENT, gl.GL_RENDERBUFFER, self.rbo)
		gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, 0)
		gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

	def view_resize_callback(self, view: UiElement):
		gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, global_vars.editor_window.scene_framebuffer)
		gl.glFramebufferTexture2D(gl.GL_READ_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, self.view.texture, 0)

		gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, self.rbo)
		gl.glRenderbufferStorage(gl.GL_RENDERBUFFER, gl.GL_DEPTH_COMPONENT24, math.floor(self.view.size.x), math.floor(self.view.size.y))
		gl.glFramebufferRenderbuffer(gl.GL_FRAMEBUFFER, gl.GL_DEPTH_ATTACHMENT, gl.GL_RENDERBUFFER, self.rbo)
		gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, 0)
		gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

	def draw(self, editor):
		window = glfw.get_current_context()
		size = glfw.get_window_size(window)

		gl.glViewport(0, 0, math.ceil(self.view.size.x), math.ceil(self.view.size.y))
		editor.render_scene()
		gl.glViewport(0, 0, *size)
		
		super().draw(editor)   

	def resize_elems(self, rebuild_elem_sprites = True):
		self.view.resize(glm.vec2(self.renderable_width, self.renderable_height), rebuild_elem_sprites)
	
class Inspector(EditorUiWindow):
	name = "Inspector"
	
	object_type = None
	def __init__(self):
		super().__init__()

		self.draw_data.padding.x = 10
		self.draw_data.padding.y = 5
		self.regen_stencil()

		self.locked = False
		self.open_data: GameObject = None
		
	def resize_elems(self, rebuild_elem_sprites = True):
		for ui_obj in self.ui_elements:
			ui_obj.resize(glm.vec2(self.renderable_width, ui_obj.size.y), rebuild_elem_sprites)

	def open_component_popup(self, source: glm.vec2):
		popup = open_popup(source)

		def set_category(popup_: Popup, component_cat: str):
			popup_.ui_elements.clear()
			def add_comp(object_: GameObject, c):
				c(object_)
				popup.deregister()

				self.ui_elements.clear()
				asyncio.run(self.build_for_object(object_))
				self.update_max_scroll()

			for component in global_vars.behavior.component_category_registry[component_cat]:
				button = Button(popup_, 150, 20, component.__name__, None)
				button.on_left_click = lambda b, o=self.open_data, c=component: add_comp(o, c)

		for component_category in global_vars.behavior.component_category_registry.keys():
			category_button = Button(popup, 150, 20, component_category, None)
			category_button.on_left_click = lambda b, c=component_category, p=popup: set_category(p, c)

		popup.register()
	
	async def build_for_object(self, data):
		if TYPE_CHECKING:
			assert isinstance(self.object_type, type[GameObject])
			assert isinstance(data, GameObject)
		self.open_data = data

		def set_name(name_in: InputField):
			data.name = name_in.get_value()
			Hierarchy.rebuild_windows()

		# Name Data
		name_in = InputField(self, self.renderable_width, 30, hint="Object Name...", starting_message=data.name)
		name_in.on_value_change = lambda n=name_in: set_name(n)
		name_in.default_val = ""

		HorizontalLine(self)

		# Transform Data
		TextElement(self, "Transform", self.renderable_width, 12).set_text_size(12).set_anchor("lm", TextRenderAnchor.middle_left)
		parentField = DropField(self, self.renderable_width, 30, "Parent Object", DragData(
			data.transform.parent.gameobject, data.transform.parent.gameobject.name) if data.transform.parent else None)
		def get_children(obj: GameObject):
			children = set()
			for child in obj.children:
				children.add(child)
				children.update(get_children(child))
			return children

		def try_set_parent(parentField: DropField, obj_: GameObject):
			if not parentField.get_value():
				obj_.transform.parent = None
				Hierarchy.rebuild_windows()
				return
			
			if parentField.get_value().object_data in get_children(data):
				self.logger.log_error("Cannot set the parent of an object to one of it's children!")
				parentField.data = None
				return
			
			elif parentField.get_value().object_data == data:
				self.logger.log_error("Cannot parent an object to itself!")
				parentField.data = None
				return
			obj_.transform.parent = parentField.get_value().object_data.transform
			Hierarchy.rebuild_windows()
		parentField.on_value_change = lambda b, object_ = data: try_set_parent(b, object_)
		build_vec3_input(self, data.transform.localpos, "Position")
		build_vec3_input(self, data.transform.localrot, "Rotation")
		build_vec3_input(self, data.transform.scale, "Size")

		HorizontalLine(self)

		format_name = lambda f: f.__name__.replace("_", " ").title()

		def open_component_menu(name: UiElement, fields: list[UiElement], component: global_vars.behavior_alias):
			popup = open_popup(name.rect.pos)
			checkbox = LabeledCheckbox(popup, 100, 20, "Enabled:", component.enabled)
			checkbox.on_value_changed += lambda f: setattr(component, "enabled", f.get_value())

			def remove(): 
				popup.deregister()
				component.destroy()

				for field in fields:
					field.destroy()

			remove_component = Button(popup, 100, 20, "Remove")
			remove_component.on_left_click += lambda _: remove()
			popup.register()

		for component in data.behaviors:
			class_fields = []
			comp_class = type(component)
			label = TextElement(self, comp_class.__name__, self.renderable_width, 30)
			label.draggable_data = DragData(component, str(component))
			class_fields.append(label)

			for var_name, var_data in vars(comp_class).items():
				if isinstance(var_data, global_vars.editor_field):
					var = getattr(component, var_name)
					if var_data.type == glm.vec3:
						build_vec3_input(self, var)

					elif var_data.type == float:
						input_field = LabeledInput(self, self.renderable_width, 20, var_name, str(var), float)
						input_field.on_value_change += lambda f, c=component, s=var_name: setattr(c, s, f.get_value() if f.get_value() else 1.0)
						input_field.validate_command = InputField.validate_float
						class_fields.append(input_field)

					elif var_data.type == str:
						input_field = LabeledInput(self, self.renderable_width, 20, var_name, var, str)
						input_field.on_value_change += lambda f, c=component, s=var_name: setattr(c, s, f.get_value())
						class_fields.append(input_field)
					
					elif var_data.type == bool:
						checkbox = LabeledCheckbox(self, self.renderable_width, 20, var_name, var)
						checkbox.on_value_changed += lambda f, comp=component, name=var_name: setattr(comp, name, f.get_value())
						class_fields.append(checkbox)

					elif issubclass(var_data.type, global_vars.behavior):
						drag_data = DragData(var, str(var))
						field = DropField(self, self.renderable_width, 20, var_name, drag_data)
						field.filter_ = lambda f, v=var_data: issubclass(type(f.object_data), v.type)
						field.on_value_change += lambda f, comp=component, name=var_name: setattr(comp, name, f.get_value().object_data if f.get_value() else None)
						class_fields.append(field)

					elif issubclass(var_data.type, global_vars.engine_data_type):
						if TYPE_CHECKING:
							var: DataType

						disp_type, val = var.display()
						if disp_type == global_vars.engine_display_methods.DROP_FIELD:
							field = DropField(self, self.renderable_width, 20, var_name, DragData(val, str(val)))
							field.filter_ = lambda f, v=var: v.filter_input(f.object_data)
							field.on_value_change += lambda f, v=var: v.set_value(f.get_value().object_data) if f.get_value() else v.set_value(None)
							class_fields.append(field)

						elif disp_type == global_vars.engine_display_methods.INT_INPUT:
							field = LabeledInput(self, self.renderable_width, 20, var_name, str(val), int)
							field.on_value_change += lambda f, v=var: v.set_value(f.get_value()) if f.get_value() else v.set_value(0)
							class_fields.append(field)

						elif disp_type == global_vars.engine_display_methods.FLOAT_INPUT:
							field = LabeledInput(self, self.renderable_width, 20, var_name, str(val), float)
							field.on_value_change += lambda f, v=var: v.set_value(f.get_value()) if f.get_value() else v.set_value(0.0)
							class_fields.append(field)

			for owner, funcs in component.editor_button_registry.items():
				if not isinstance(component, owner):
					continue

				for func in funcs:
					button_ = Button(self, self.renderable_width, 20, format_name(func), 
					                 lambda f=func, c=component: f(c))
					class_fields.append(button_)
			class_fields.append(HorizontalLine(self))
			label.on_right_click += lambda n, f=class_fields, c=component: open_component_menu(n, f, c)
		add_comp_button = Button(self, self.renderable_width, 20, "Add Behavior", None)
		add_comp_button.on_left_click += lambda b = add_comp_button: self.open_component_popup(b.rect.pos)

	async def build(self, data):
		self.scroll = 0.0
		if self.locked:
			return
		
		self.ui_elements.clear()        
		if isinstance(data, self.object_type):
			await self.build_for_object(data)
		
		self.update_max_scroll()
	
	@classmethod
	def set_data(cls, data):
		if not cls.object_type:
			cls.object_type = getattr(sys.modules["ghost_engine.object"], "GameObject")

		for inst in cls.instances:
			asyncio.run(inst.build(data))

class Hierarchy(EditorUiWindow):
	name = "Hierarchy"

	class HierarchyObject(UiElement):
		can_claim_focus = True
		def __init__(self, object: GameObject, parent, width, height, **kwrds):
			super().__init__(parent, width, height, **kwrds)

			self.object = object
			if len(object.children) == 0:
				self.label = TextButton(None, width, height, object.name)
				self.label.pos_offset = self.pos_offset  
				self.label.on_left_click += lambda b: Inspector.set_data(self.object)
				self.label.on_right_click += lambda _: self.open_object_popup()
			else:
				self.label = DropdownButton(None, width, height, object.name)
				self.label.pos_offset = self.pos_offset
				self.label.label.on_left_click += lambda b: Inspector.set_data(self.object)
				self.label.auto_populate = True
				self.label.auto_populate_func = lambda offset: self.build_layer(self.object, None, self.size.x, offset)
				self.label.label.on_right_click += lambda _: self.open_object_popup()

			self.rect = self.label.rect
			self.draggable_data = DragData(self.object, self.object.name)

		def open_object_popup(self):
			popup = open_popup(self.rect.bottomleft)
			def delete():
				self.object.destroy()
				popup.deregister()

			Button(popup, 100, 20, "Delete", delete)
			popup.register()
			
		def get_height(self):
			return self.label.size.y
		
		@classmethod
		def build_layer(cls, layer: GameObject | list[GameObject], parent: EditorUiWindow = None, width: int = 0, offset: int = 0) -> list[Hierarchy.HierarchyObject]:
			buttons = []
			if isinstance(layer, list):
				for object_ in layer:
					hierarchy_obj = cls(object_, parent, parent.renderable_width if parent else width, 12)
					hierarchy_obj.pos_offset.x = offset
					buttons.append(hierarchy_obj)
			else:
				for child in layer.children:
					hierarchy_obj = cls(child, parent, parent.renderable_width if parent else width, 12)
					hierarchy_obj.pos_offset.x = offset
					buttons.append(hierarchy_obj)
			return buttons

		def resize(self, size, rebuild_sprite = True):
			self.label.resize(size, rebuild_sprite)
			return super().resize(size, rebuild_sprite)

		def draw(self, editor, pos):
			if self.rect.pos != pos:
				self.rect.move_to(glm.vec2(*pos))
			self.label.draw(editor, pos)

		def handle_input(self, keycodes, mouse_buttons, input_handler):
			self.label.handle_input(keycodes, mouse_buttons, input_handler)

	@classmethod
	def setup(cls):
		global_vars.scene_manager().on_scene_load += cls.start_rebuild

	def __init__(self):
		super().__init__()

		self.draw_data.padding.x = 5
		self.draw_data.padding.y = 5
		self.regen_stencil()

		self.manager = global_vars.scene_manager()

		self.object_type = None
		self.create_object_button: Button = Button(self, 100, 30, "Create Gameobject", self.create_object)

		Hierarchy.instances.add(self)
		self.build()

		self.old = False

	def create_object(self, b):
		if not self.object_type:
			self.object_type = getattr(sys.modules["ghost_engine.object"], "GameObject")
		
		new_obj = self.object_type("New Gameobject", self.manager.materials["base_mat"])
		self.manager.scene.game_objects.append(new_obj)
		
		self.HierarchyObject(new_obj, self, self.renderable_width, 12)

	def resize_elems(self, rebuild_elem_sprites = True):
		for ui_elem in self.ui_elements:
			ui_elem.resize(glm.vec2(self.renderable_width - ui_elem.pos_offset.x, ui_elem.size.y), rebuild_elem_sprites)

	def build(self):
		self.old = False
		self.ui_elements.clear()

		self.ui_elements.append(self.create_object_button)

		if not self.manager.scene: return
		root_objects = list(filter(lambda object_: object_.transform.parent == None, self.manager.scene.game_objects))
		self.HierarchyObject.build_layer(root_objects, self)

	@classmethod
	def start_rebuild(cls, _ = None):
		cls.rebuild_windows()

	@classmethod
	def rebuild_windows(cls):
		for inst in cls.instances:
			inst: Hierarchy
			inst.build()

	def draw(self, editor):	
		if self.old:
			self.build()
		super().draw(editor)

	def handle_input(self, key_codes, mouse_buttons, input_handler):
		return super().handle_input(key_codes, mouse_buttons, input_handler)

# TODO: Completely rebuild the scene window
class Scenes(EditorUiWindow):
	name = "Scenes"
	def __init__(self):
		super().__init__()
		self.scene_manager = global_vars.scene_manager()

		self.draw_data.padding = glm.vec2(10, 10)
		self.regen_stencil()

		self.list_view = ListView(self, self.renderable_width, self.renderable_height, self.scene_manager.scenes)
		self.list_view.select_item_callback = self.select_scene_callback

		self.selected_scene: ListValue = None
		def open_scene():
			self.scene_manager.load_scene(self.selected_scene.val, False)

		self.horiz_group = HorizontalLayout(self, self.renderable_width, 50, [
			scene_label := TextElement(None, "", 1, 1),
			scene_index := TextElement(None, "", 1, 1),
			Button(None, 4, 4, "Open", open_scene)
		])
		self.horiz_group.padding.x = 5
		self.horiz_group.padding.y = 5
		self.horiz_group.rebuild_elems()
		self.scene_label = scene_label
		self.scene_index = scene_index

		self.horiz_group.shown = False

	def select_scene_callback(self, info: ListValue):
		self.scene_label.message = info.val
		self.scene_label.old = True

		self.scene_index.message = str(info.index)
		self.scene_index.old = True

		self.horiz_group.shown = True
		self.list_view.shown = False
		self.selected_scene = info

	def resize_elems(self, rebuild_elem_sprites = True):
		self.list_view.resize(glm.vec2(self.renderable_width, self.renderable_height - 30), rebuild_elem_sprites)
		self.horiz_group.resize(glm.vec2(self.renderable_width, 50), rebuild_elem_sprites)

@dataclass
class LogColor:
	format_str: str
	dim_col: str
	norm_col: str
	bright_col: str

class LogColors(Enum):
	RED = LogColor(colorama.Fore.RED, "#c61111", "#ff0000", "#fb4242")
	WHITE = LogColor(colorama.Fore.WHITE, "#888888", "#afafaf", "#ffffff")
	YELLOW = LogColor(colorama.Fore.YELLOW, "#EECC46", "#FFD738", "#FFCC00")

@dataclass(frozen=True)
class LogStr:
	color: tuple[int, int, int]
	text: str
	style: TextStyle

class ConsoleWindow(EditorUiWindow):
	name = "Console"
	console = ConsoleLogger()
	default_max_scroll = True
	def __init__(self):
		super().__init__()
		self.console.write_callback = self.update

		self.draw_data.padding.x = 10
		self.draw_data.padding.y = 10
		self.regen_stencil()

	@staticmethod
	def hex_to_decimal_list(hex_: str):
		return [int(hex_[i:i+2], 16) for i in range(0, len(hex_), 2)]

	@staticmethod
	def format_str(data: str):
		color = "#ffffff"
		style = TextStyle.NORMAL
		for col in list(LogColors):
			name, col_data = col.name, col.value

			if data.startswith(col_data.format_str):
				data = data.replace(col_data.format_str, "")
				if data.startswith(colorama.Style.DIM):
					color = col_data.dim_col
					data = data.replace(colorama.Style.DIM, "")
					break

				if data.startswith(colorama.Style.NORMAL):
					color = col_data.norm_col
					data = data.replace(colorama.Style.NORMAL, "")
					break

				if data.startswith(colorama.Style.BRIGHT):
					color = col_data.bright_col
					data = data.replace(colorama.Style.BRIGHT, "")
					break
		
		if data.startswith("\x1b[3m"):
			style = TextStyle.ITALICS
			data = data.replace("\x1b[3m", "")

		data = data.removesuffix(colorama.Style.RESET_ALL + colorama.Fore.RESET)
		return LogStr(__class__.hex_to_decimal_list(color[1:]), data, style)

	def add_data(self, data: str):
		log_str = self.format_str(data)
		elem = TextElement(None, log_str.text, self.renderable_width, 12, build_texture=False)
		elem.style = log_str.style
		elem.color = tuple(log_str.color)

		elem.set_text_size(12)
		elem.set_anchor("lt", TextRenderAnchor.top_left)
		elem.parent = self

		with self.list_lock:
			self.ui_elements.append(elem)
			self.ui_elements = self.ui_elements[-self.console.max_length:]

		self.update_max_scroll()

	def resize_elems(self, rebuild_elem_sprites = True):
		for ui_elem in self.ui_elements:
			ui_elem.resize(glm.vec2(self.renderable_width, ui_elem.size.y), rebuild_elem_sprites)
	
	@classmethod
	def update(cls, data: str):
		for inst in cls.instances:
			inst.add_data(data)

class FileViewer(EditorUiWindow):
	RBT_REPLACEMENTS = {"ClassName": None}

	name = "Files"
	def __init__(self):
		super().__init__()

		self.layout_mode = LayoutMode.HORIZONTAL
		self.draw_data.padding.x = 10
		self.draw_data.padding.y = 10
		self.old = True

		self.selected_dir = Path("assets")

		# Template files
		self.script_templates: list[Path] = []
		for dirpath, dirnames, filenames in self.selected_dir.walk():
			for filename in filenames:
				if filename.endswith(".rbt"):
					self.script_templates.append(dirpath / filename)

		self.excluded_directories = {"__pycache__", ".vscode"}

		def get_subdirectories(path: Path) -> list[Path] | None:
			subdirectories = []
			for subpath in path.iterdir():
				if subpath.is_dir() and not subpath.name in self.excluded_directories:
					subdirectories.append(subpath)

			return None if subdirectories == [] else subdirectories

		def autofill_dropdown(pkg: Path, offset: int):
			elems = []

			subdirectories = get_subdirectories(pkg)
			for subpkg in subdirectories:
				if get_subdirectories(subpkg):
					elems.append(dropdown:=DropdownButton(None, 75, 12, subpkg.name))
					dropdown.label.on_left_click += lambda pkg_=subpkg: self.route_to(pkg_)
					dropdown.auto_populate = True
					dropdown.auto_populate_func = lambda o, pkg_=subpkg: autofill_dropdown(pkg_, o)

					dropdown.label.edge_offset[0] += offset
					dropdown.label.sprite = dropdown.label.build_sprite()
					dropdown.label.rebuild_texture()

				else:
					elems.append(button := TextButton(None, 75, 12, subpkg.name))
					button.on_left_click += lambda o, pkg_=subpkg: self.route_to(pkg_)
					button.edge_offset[0] += offset

					button.sprite = button.build_sprite()
					button.rebuild_texture()

			return elems

		self.sidebar = []
		self.sidebar_padding = 5
		for pkg in sorted(self.selected_dir.iterdir(), key=lambda p: p.name == "GhostEngine"):
			if pkg.name in self.excluded_directories: continue

			if get_subdirectories(pkg):
				self.sidebar.append(dropdown:=DropdownButton(None, 75, 12, pkg.name))

				dropdown.label.on_left_click += lambda o, pkg_=pkg: self.route_to(pkg_)
				dropdown.auto_populate = True
				dropdown.auto_populate_func = lambda o, pkg_=pkg: autofill_dropdown(pkg_, o)
			else:
				self.sidebar.append(txt_button := TextButton(None, 75, 12, pkg.name))
				txt_button.on_left_click += lambda o, pkg_=pkg: self.route_to(pkg_)

			# self.sidebar.append(HorizontalLine(None, width=75, height=2))
		self.sidebar.reverse()
		
		self.build_sprite()
		self.rebuild_texture()
		self.regen_stencil()

	def route_to(self, new_path: Path):
		self.selected_dir = new_path
		self.old = True

	async def build(self):
		self.ui_elements.clear()

		for file in sorted(os.listdir(self.selected_dir), key=lambda x: (not (self.selected_dir / x).is_dir(), x.lower())):
			filepath = self.selected_dir / file
			# Exclude __pycache__ from directory list
			if file == "__pycache__": 
				continue

			if filepath.is_dir() and not filepath.name.startswith("."):
				button = Button(self, 100, 100, filepath.name)
				button.on_left_click += lambda o, f = filepath: self.route_to(f)

			elif filepath.is_file():
				# Now we need to get the file type!
				file_suffix = filepath.suffix
				if file_suffix == ".py":
					Button(self, 100, 100, filepath.name, lambda o, f = filepath.absolute(): subprocess.run(["code", "-r", "assets", str(f)], shell=True))

				elif file_suffix == ".rscene":
					Button(self, 100, 100, filepath.name, lambda o, f = filepath: modules.scene_manager().load_scene_async(f.name.removesuffix(".rscene"), alert_scripts=False))

				else:
					button = Button(self, 100, 100, filepath.name, None)
					button.draggable_data = DragData(str(filepath), str(filepath))

		self.update_max_scroll()

	class FileTypes(Enum):
		SCRIPT = 0

	def create_file(self, filename: str, file_type: FileTypes, *args):
		match file_type:
			case self.FileTypes.SCRIPT:
				behavior_name, template_id = args
				self.RBT_REPLACEMENTS["ClassName"] = behavior_name

				template: Path = self.script_templates[template_id]
				template_data = template.read_text()
				for key, value in self.RBT_REPLACEMENTS.items():
					template_data = template_data.replace(key, value)

				path: Path = self.selected_dir / filename
				path.write_text(template_data)

				self.RBT_REPLACEMENTS["ClassName"] = None

	def open_new_file_subpopup(self, popup: Popup, button):
		subpopup = popup.open_subpopup(button)
		def open_new_script_subpopup(popup: Popup, button):
			subpopup = popup.open_subpopup(button)

			bn_ = InputField(subpopup, 120, 20, "Behavior Name", "empty_class")
			fn_ = InputField(subpopup, 120, 20, "File Name", "empty_behavior.py")

			button = Button(subpopup, 120, 20, "Create", None)
			button.on_left_click += lambda bn=bn_, fn=fn_: self.create_file(fn.get_value(), self.FileTypes.SCRIPT, bn.get_value(), 0)

		button = Button(subpopup, 100, 20, "New Behavior", None)
		button.on_left_click += lambda p=subpopup, b=button: open_new_script_subpopup(p, b)

	def handle_input(self, key_codes, mouse_buttons, input_handler):
		if input_handler.get_mouse_button_down(mouse_buttons.RIGHT) and not self.sidebar_rect.collide_point(glm.vec2(input_handler.mouse_pos)):
			if self.selected_dir.parts[-1] != "assets":
				popup = open_popup(glm.vec2(input_handler.mouse_pos))
				button = Button(popup, 90, 20, "New File", None)
				button.on_left_click = lambda p=popup, b=button: self.open_new_file_subpopup(p, b)
				button = Button(popup, 90, 20, "New Directory", None)
				button = Button(popup, 90, 20, "Reload", reload_behaviors)
				popup.register()

		return super().handle_input(key_codes, mouse_buttons, input_handler)

	def draw(self, editor):
		if self.old:
			asyncio.run(self.build())
			self.old = False

		return super().draw(editor)

class Game(EditorUiWindow):
	name = "Game"

	def __init__(self):
		super().__init__()
		self.draw_data.padding = glm.vec2(10, 10)
		self.playing = False

		self.scene_manager = global_vars.scene_manager()
		play_button = Button(self, self.renderable_width, 20, "Play", None)
		play_button.on_left_click += self.play_game_button_callback
		self.play_button = play_button

		self.view = UiElement(self, 0, 0)
		self.view.resize_callback = self.view_resize_callback

		self.fbo = gl.glGenFramebuffers(1)
		gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.fbo)
		gl.glFramebufferTexture2D(gl.GL_READ_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, self.view.texture, 0)

		self.rbo = gl.glGenRenderbuffers(1)
		gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, self.rbo)
		gl.glRenderbufferStorage(gl.GL_RENDERBUFFER, gl.GL_DEPTH_COMPONENT24, math.floor(self.view.size.x), math.floor(self.view.size.y))
		gl.glFramebufferRenderbuffer(gl.GL_FRAMEBUFFER, gl.GL_DEPTH_ATTACHMENT, gl.GL_RENDERBUFFER, self.rbo)
		gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, 0)
		gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)  

		self.update_game = True
		self.game_cursor_visibility = None

	def view_resize_callback(self, view: UiElement):
		gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.fbo)
		gl.glFramebufferTexture2D(gl.GL_READ_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, self.view.texture, 0)

		gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, self.rbo)
		gl.glRenderbufferStorage(gl.GL_RENDERBUFFER, gl.GL_DEPTH_COMPONENT24, math.floor(self.view.size.x), math.floor(self.view.size.y))
		gl.glFramebufferRenderbuffer(gl.GL_FRAMEBUFFER, gl.GL_DEPTH_ATTACHMENT, gl.GL_RENDERBUFFER, self.rbo)
		gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, 0)
		gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)      

	def resize_elems(self, rebuild_elem_sprites = True):
		self.play_button.resize(glm.vec2(self.renderable_width, 20), rebuild_elem_sprites)
		self.view.resize(glm.vec2(self.renderable_width, self.renderable_height - 30), rebuild_elem_sprites)

	def play_game_button_callback(self, _):
		if not self.playing:
			setattr(self.scene_manager, "__last_state__", self.scene_manager.scene)
			setattr(self.scene_manager, "__last_camera__", self.scene_manager.active_camera())

			lights = {}
			for key in modules.light_type.lights:
				lights[key] = modules.light_type.lights[key].copy()
				modules.light_type.lights[key].clear()
			setattr(self.scene_manager, "__last_light_state__", lights)

			behavior_reg = {}
			for key in modules.behavior.behavior_instances.keys():	
				behavior_reg[key] = modules.behavior.behavior_instances[key].copy()
				modules.behavior.behavior_instances[key].clear()
			setattr(self.scene_manager, "__behavior_inst_reg__", behavior_reg)

			self.scene_manager.active_camera = None
			self.scene_manager.scene = None

			self.scene_manager.load_scene(self.scene_manager.cur_scene, True)

			WindowDrawer().lock_focus = True
			self.update_game = True

		else:
			self.scene_manager.unload_scene()

			self.scene_manager.scene = self.scene_manager.__last_state__
			modules.light_type.lights = self.scene_manager.__last_light_state__
			self.scene_manager.active_camera = weakref.ref(self.scene_manager.__last_camera__)
			modules.behavior.behavior_instances = self.scene_manager.__behavior_inst_reg__
			del self.scene_manager.__last_state__, self.scene_manager.__last_light_state__, self.scene_manager.__last_camera__, self.scene_manager.__behavior_inst_reg__

			WindowDrawer().lock_focus = False
			self.update_game = False

		self.playing = not self.playing

	def draw(self, editor):
		window = glfw.get_current_context()
		size = glfw.get_window_size(window)

		gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.fbo)
		gl.glEnable(gl.GL_DEPTH_TEST)

		gl.glClearColor(0.25, 0.25, 1, 1)
		gl.glClear(gl.GL_DEPTH_BUFFER_BIT | gl.GL_COLOR_BUFFER_BIT)

		gl.glViewport(0, 0, math.ceil(self.view.size.x), math.ceil(self.view.size.y))
		if self.playing:
			if self.update_game:
				self.scene_manager.update_scene()

			else:
				if self.scene_manager.active_camera and self.scene_manager.active_camera():
					view_mat = self.scene_manager.active_camera().get_view_mat()
					proj_mat = self.scene_manager.active_camera().get_projection_mat()
					view_pos = self.scene_manager.active_camera().get_view_pos()
	
				else:
					view_mat = glm.lookAt(glm.vec3(0, 0, 0), glm.vec3(0, 0, 5), glm.vec3(0, 1, 0))
					width, height = glfw.get_window_size(glfw.get_current_context())
					proj_mat = glm.perspective(glm.radians(60), width/height, 0.01, 1000)
					
					view_pos = glm.vec3(0, 0, 0)

				self.scene_manager.render_scene(view_mat, proj_mat, view_pos)
				self.scene_manager.just_loaded = True

		else:
			if self.scene_manager.active_camera and self.scene_manager.active_camera():
				view_mat = self.scene_manager.active_camera().get_view_mat()
				proj_mat = self.scene_manager.active_camera().get_projection_mat()
				view_pos = self.scene_manager.active_camera().get_view_pos()

			else:
				view_mat = glm.lookAt(glm.vec3(0, 0, 0), glm.vec3(0, 0, 5), glm.vec3(0, 1, 0))
				width, height = glfw.get_window_size(glfw.get_current_context())
				proj_mat = glm.perspective(glm.radians(60), width/height, 0.01, 1000)
				
				view_pos = glm.vec3(0, 0, 0)
				
			self.scene_manager.render_scene(view_mat, proj_mat, view_pos)

		gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
		gl.glDisable(gl.GL_DEPTH_TEST)
		gl.glViewport(0, 0, *size)
		
		return super().draw(editor)

	def handle_input(self, key_codes, mouse_buttons, input_handler):
		if input_handler.get_key_down(key_codes.k_escape):
			self.update_game = not self.update_game

			if self.update_game:
				width, height = glfw.get_window_size(glfw.get_current_context())
				
				input_handler.set_cursor_pos(width//2, height//2)
				input_handler.set_cursor_visibility(self.game_cursor_visibility)
				WindowDrawer().lock_focus = True
			else:
				self.game_cursor_visibility = global_vars.cursor_states(input_handler.get_cursor_visibility())
				input_handler.set_cursor_visibility(global_vars.cursor_states.NORMAL)
				WindowDrawer().lock_focus = False				
			
		return super().handle_input(key_codes, mouse_buttons, input_handler)
