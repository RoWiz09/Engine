from __future__ import annotations
from ..core.logger import Logger
from ..action import Action

from typing import TYPE_CHECKING, Any, TypeAlias, TypeVar
if TYPE_CHECKING:
    from ..object import GameObject as object
    from .collider_type import CollisionInfo
else:
    object: TypeAlias = Any
    collider: TypeAlias = Any

from ..decorators import NonOverrideable
from ..engine_type import EngineType
import uuid

class RegisterEditorButton:
    def __init__(self, func):
        self.function = func

    def __set_name__(self, owner: Behavior, name):
        if not owner in Behavior.editor_button_registry:
            Behavior.editor_button_registry[owner] = []

        Behavior.editor_button_registry[owner].append(self.function)

    def __call__(self, *args, **kwds):
        return self.function(*args, **kwds)

class AdvancedBehavior:
    """
    An interface, adding callbacks to a base behavior for the following events:
    - `on_set_enabled`: Ran whenever the @enabled.setter method is called.
    """
    def __init_subclass__(cls):
        if not issubclass(cls, Behavior):
            Logger("ADVANCED BEHAVIOR").log_fatal("Cannot use AdvancedBehavior on a non-behavior object!")

        enabled = getattr(cls, "enabled", None)
        if isinstance(enabled, property):
            original_setter = enabled.fset
            def new_enabled_setter(inst: AdvancedBehavior, val):
                original_setter(inst, val)
                inst.on_set_enabled(inst)
            
            cls.enabled = property(
                enabled.fget,
                new_enabled_setter,
                enabled.fdel,
                enabled.__doc__
            )
        
        else:
            Logger("ADVANCED BEHAVIOR").log_error("Behavior.enabled attribute is not a property!")

    def __init__(self, gameobject):
        try:
            super().__init__(gameobject)
        except:
            super().__init__()

        self.on_set_enabled = Action()
        """Called when setting the behavior's enabled state. Listeners must take the behavior instance as an argument."""
    
    def on_editor_reload(self):
        """
            A method called when the editor reloads scripts.
        """
        pass

class PhysicsBehavior:
    """
    An interface, adding methods for the following events:
    - `on_collision` (variants: `_start`, `_exit`): Called when two collision objects collide with each other.
    - `on_trigger` (variants: `_start`, `_exit`): Called when a trigger collider on this gameobject is entered.
    """

    # Collisions
    def on_collision_start(self, other: CollisionInfo):
        """
        Called upon a collision 'starting', or the first collision between two gameobjects.
        
        :param other: The colliding collision object
        :type other: Object
        """
        pass

    def on_collision(self, other: CollisionInfo):
        """
        Continuously called while there is a collision between two gameobjects.
        
        :param other: The colliding collision object
        :type other: Object
        """
        pass

    def on_collision_exit(self, other: CollisionInfo):
        """
        Called when there is no longer a collision between two gameobjects.
        
        :param other: The collision object collided with
        :type other: Object
        """
        pass

    # Triggers
    def on_trigger_start(self, other: CollisionInfo):
        """
        Called upon a trigger 'starting', or the first trigger collision between two gameobjects.
        
        :param other: The colliding collision object
        :type other: Object
        """
        pass

    def on_trigger(self, other: CollisionInfo):
        """
        Continuously called while there is a trigger collision between two gameobjects.
        
        :param other: The colliding collision object
        :type other: Object
        """
        pass

    def on_trigger_exit(self, other: CollisionInfo):
        """
        Called when there is no longer a trigger collision between two gameobjects.
        
        :param other: The collision object collided with
        :type other: Object
        """
        pass

class RenderBehavior:
    """
    An interface, adding methods for the following events:
    - `pre_render`: A method called before rendering any objects.
    - `on_render`: A method called when rendering objects. Recommended use is to draw a mesh.
    - `post_render`: A method called after rendering all objects in the scene.
    """

    def pre_render(self):
        """
            Called before rendering any objects, used by the mesh class to set up VBO's/VAO's.
        """
        pass

    def on_render(self):
        """
            Called during SceneManager.render_scene(); used by the mesh class to render meshes.
        """
        pass

    def post_render(self):
        """
            Called after rendering all objects.
        """
        pass

class Behavior(EngineType):
    """
    The basic class all game scripts are required to inherit from. Implements events for:
    - `update`: Called every 'update', or 'tick', during the game's runtime.
    - `fixed_update`: Called ~50 times every second, typically used for physics.
    - `on_frame` (`_start` / `_end`): Called at the start or end of a frame, respectively.
    - `on_scene` (`_load` / `_unload`): Called when a scene is loaded or unloaded, respectively. Most useful when attached to static objects.
    """
    component_category_registry: dict[str, list[Behavior]] = {}
    """
        A dictionary which contains the category string, as well as a list of behaviors which belong to it.
    """

    behavior_instances = {}
    """
        A dictionary which binds every behavior type to a set with every gameobject with it.
    """

    category = "General"
    editor_button_registry = {}

    required_behaviors: tuple[Behavior] = ()
    """
        Behaviors which are required for this behavior to be applied. Should be a tuple containing the behaviors.
    """

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)

        # Skip abstract base classes
        if cls is Behavior:
            return

        if not cls.category in Behavior.component_category_registry.keys():
            Behavior.component_category_registry[cls.category] = []
        Behavior.component_category_registry[cls.category].append(cls)
        Behavior.behavior_instances[cls] = set()
    
    @classmethod
    def from_inst(cls, inst: Behavior):
        new_inst = cls(inst.gameobject)
        for var in vars(inst):
            value = getattr(inst, var)
            setattr(new_inst, var, value)

        return new_inst

    @staticmethod
    def copy(base, gameobject: object):
        new_inst = type(base)(gameobject)
        for var in vars(base):
            value = getattr(base, var)
            setattr(new_inst, var, value)
        return new_inst

    def __init__(self, gameobject: object):
        self.__gameobject: object = gameobject
        self.__enabled = True

        for behavior in self.required_behaviors:
            if isinstance(behavior, type(self)):
                Logger("BEHAVIORS").log_warning(f"Behavior {type(self)} requires itself! This requirement has been ignored!")
                continue
            if self.__gameobject.has_behavior(behavior):
                continue
            behavior(self.__gameobject)

        self.behavior_instances[type(self)].add(gameobject)
        self.component_id = uuid.uuid4()
        gameobject.add_behavior(self)

        self.on_destroy = Action()
        """Called when this behavior instance is destroyed. Listeners must take a behavior instance as an argument."""

        try:
            super().__init__(gameobject)
        except Exception as e:
            super().__init__()

    def load(self):
        """
            Called after all varibles have been assigned by the SceneManager.
        """
        pass

    @property
    def gameobject(self):
        return self.__gameobject
    
    @property
    def enabled(self):
        return self.__enabled
    
    @enabled.setter
    def enabled(self, value: bool):
        if isinstance(value, bool):
            self.__enabled = value
        else:
            Logger("CORE").log_error("Behavior.enabled must be set to a boolean value.")

    @property
    def window(self):
        from ..core.window import Window
        return Window()
    
    # Frame methods
    @classmethod
    def on_frame_start(cls):
        """
        Called upon the start of a frame. This is a class method, and as such, will only be called once per class.
        """
        pass

    @classmethod
    def on_frame_end(cls):
        """
        Called upon the end of a frame. This is a class method, and as such, will only be called once per class.
        """
        pass
    
    # Update methods
    def update(self, dt:float):
        """
            Runs every tick.
            Args:
                dt (float): Deltatime
        """

    def fixed_update(self):
        """
            Runs 50 times every second. Usually used for physics, or timers.\n
            Sometimes it'll run 51 or 49 times per second, so it'll be slightly off.
        """
        pass    

    # Scene methods
    def on_scene_load(self, scene_info):
        """
            Called when the scene loads!
            Args:
                scene_info (SceneInfo): The SceneInfo object for the loaded scene
        """
        pass

    def on_scene_unload(self, scene_info):
        """
            Called when the scene unloads!
            Args:
                scene_info (SceneInfo): The SceneInfo object for the unloaded scene
        """
        pass

    @NonOverrideable
    def destroy(self):
        self.on_destroy(self)
        Behavior.behavior_instances[type(self)].remove(self.__gameobject)
        self.gameobject.remove_behavior(self)

    def __str__(self):
        return f"{self.__class__.__name__}@{self.gameobject.name}"

    def instaniate[T: Behavior](ref: T) -> T:
        object_: object = ref.gameobject.copy()

        behaviors: list[Behavior] = []
        for behavior in ref.gameobject.behaviors:
            behaviors.append(type(behavior).copy(ref, object_))

        object_.add_behaviors(behaviors)
        for behavior in behaviors:
            behavior.load()

        return object_.get_behavior(type(ref))

class EditorField:
    def __init__(self, field_type: type, default=None):
        self.type = field_type
        self.default = default
        self.name = None

    def __set_name__(self, owner, name):
        self.name = name

    def __get__(self, instance, owner):
        if instance is None:
            return self
        return instance.__dict__.get(self.name, self.default)

    def __set__(self, instance, value):
        last = instance.__dict__.get(self.name, None)
        if type(value) == self.type or value is None:
            instance.__dict__[self.name] = value
        else:
            instance.__dict__[self.name] = self.type(value)
        
        if self.name+"_listener" in instance.__dict__:
            instance.__dict__[self.name+"_listener"](last)

    def add_listener(self, instance, listener):
        instance.__dict__[self.name+"_listener"] = listener
        