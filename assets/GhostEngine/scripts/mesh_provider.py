from ghost_engine.scripting.behavior import Behavior, EditorField
from ghost_engine.datatypes.model_type import Model

from ghost_engine.core.scene_manager import SceneManager
from ghost_engine.core.model_loader import ModelLoader
from ghost_engine.rendering.material import Material

from ghost_engine.action import Action
from ghost_engine.core.packer import Pack
from pathlib import Path
from pyglm import glm

class MeshProvider(Behavior):
    mesh_path: EditorField | str | Model = EditorField(Model, Model.empty())

    def __init__(self, gameobject):
        super().__init__(gameobject)
        self.__on_change = Action()
        type(self).mesh_path.add_listener(self, self.mesh_path_listener)
    
    def add_change_listener(self, listener):
        self.__on_change += listener
        listener(self)

    def remove_change_listener(self, listener):
        self.__on_change -= listener

    def mesh_path_listener(self, _):
        if isinstance(self.mesh_path, str):
            self.mesh_path = Model(self.mesh_path)
            return
        self.__on_change(self)

    @property
    def mesh(self):
        submeshes = {}
        for mesh in ModelLoader.load_obj(self.mesh_path.get_value()):
            submeshes[mesh] = Material.DEFAULT

        return submeshes

    @property
    def vertices(self):
        path = Path(self.mesh_path.get_value())
        
        data = Pack().get_contents(path)
        lines = data.splitlines()

        verts = []
        for line in lines:
            if not line.startswith("v "):
                continue
        
            verts_ = line.split()[1:4]
            point = glm.vec3([float(x) for x in verts_])
            verts.append(point)

        return verts