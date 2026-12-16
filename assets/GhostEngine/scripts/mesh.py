from __future__ import annotations
from ghost_engine.scripting.behavior import Behavior, RenderBehavior, EditorField, RegisterEditorButton

from .mesh_provider import MeshProvider
from ghost_engine.mesh_builder import MeshBuilder

from ghost_engine.core.packer import Pack

from ghost_engine.object import GameObject
from ghost_engine.rendering.material import Material

from OpenGL import GL
import numpy as np
import hashlib

import os

class Mesh(Behavior, RenderBehavior):
    category = "Rendering"

    # Class-level registry for shared mesh data
    _mesh_registry = {}
    mesh_provider: MeshProvider | EditorField = EditorField(MeshProvider)

    def __init__(self, gameobject):
        super().__init__(gameobject)

        self.submeshes: dict[MeshBuilder.Mesh, Material] = {}
        type(self).mesh_provider.add_listener(self, self.mesh_provider_listener)

    def mesh_provider_listener(self, last: MeshProvider):
        if last:
            last.remove_change_listener(self.load_mesh)
        if self.mesh_provider:
            self.mesh_provider.add_change_listener(self.load_mesh)

        if self.mesh_provider is None:
            self.submeshes = {}
            return

        else:
            self.submeshes = self.mesh_provider.mesh

    def load_mesh(self, provider: MeshProvider):
        self.submeshes = self.mesh_provider.mesh
    
    def on_render(self):
        if not self.enabled:
            return
            
        for mesh, mat in self.submeshes.items():
            mat.use()
            mat.shader.set_mat4("uModel", self.gameobject.transform.get_model_matrix())

            mesh.render()
    
    @classmethod
    def create_from_builder(cls, mesh_builder: MeshBuilder, gameobject: GameObject):
        inst = cls(gameobject)
        inst.submeshes[mesh_builder.build_mesh()] = Material.DEFAULT

        del inst.mesh_path

        return inst