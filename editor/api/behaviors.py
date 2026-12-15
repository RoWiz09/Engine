from __future__ import annotations

from pathlib import Path
import importlib

class BehaviorHandler:
    INSTANCE = None
    def __new__(cls):
        if BehaviorHandler.INSTANCE is None:
            BehaviorHandler.INSTANCE = super().__new__(cls)
        return BehaviorHandler.INSTANCE

    def __init__(self):
        if hasattr(self, "__initalized__"):
            return
        
        self.behaviors = []
        for dirpath, dirnames, files in Path("./assets/").walk():
            for file in files:
                if file.endswith(".py"):
                    filepath = dirpath / file.removesuffix(".py")
                    module, package = self.convert_to_module(filepath)
                    module_data = importlib.import_module(module, package)

        setattr(BehaviorHandler.INSTANCE, "__initalized__", True)

    def convert_to_module(self, filepath: Path):
        return (".".join(seg for seg in filepath.parts), ".".join(seg for seg in filepath.parts[:-1]))