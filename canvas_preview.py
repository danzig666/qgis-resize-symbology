"""Temporary, canvas-only layers for the modeless resize preview."""

from .scaling import resized
from .labels import resized_labels


class CanvasPreview:
    def __init__(self, canvas, layers):
        self.canvas = canvas
        self.targets = {layer.id(): layer for layer in layers}
        self.copies = {}
        self.switching = False
        self.originals = {}
        self.current = None
        self.notice = ""

    def _set_layers(self, layers):
        # layersChanged also fires for our own swaps. Only external layer
        # changes should trigger another preview.
        self.switching = True
        try:
            self.canvas.setLayers(layers)
        finally:
            self.switching = False

    def restore(self):
        if not self.originals:
            return
        # Replace just our temporary layers, keeping any unrelated changes
        # to canvas membership/order made while the dialog was open.
        original = [self.originals.get(layer.id(), layer) for layer in self.canvas.layers()]
        self.canvas.stopRendering()
        self._set_layers(original)
        self.canvas.clearCache()
        self.canvas.refresh()
        self.originals.clear()
        self.current = None
        self.notice = ""

    def update(self, factor, include_labels):
        if factor == 1:
            self.restore()
            return ""
        if self.canvas.theme():
            self.restore()
            return "The canvas follows a map theme. Switch to the main map to preview changes."
        if self.current == (factor, include_labels):
            return self.notice
        if self.canvas.isFrozen() or not self.canvas.renderFlag():
            self.restore()
            return "Map rendering is paused."
        visible = [self.originals.get(layer.id(), layer) for layer in self.canvas.layers()]
        overrides = self.canvas.layerStyleOverrides()
        staged = {}
        skipped = []

        # Render groups are a single canvas layer. Swapping their children
        # can mutate the original blend modes, so leave those groups intact.
        def grouped(group):
            for child in group.childLayers():
                if child.id() in self.targets:
                    skipped.append(child.name())
                if hasattr(child, "childLayers"):
                    grouped(child)

        for source in visible:
            if hasattr(source, "childLayers"):
                grouped(source)
                continue
            key = source.id()
            if key not in self.targets or key in staged:
                continue
            # A provider clone does not include pending edits. Do not silently
            # show stale features or replace an explicit map style override.
            if source.isModified() or key in overrides:
                skipped.append(source.name())
                continue
            if key not in self.copies:
                copy = source.clone()
                if not copy or not copy.isValid() or copy.id() == key:
                    raise ValueError("Cannot copy " + source.name())
                self.copies[key] = copy
            # Always resize from the untouched project objects, never the last preview.
            labels = source.labeling() if source.labelsEnabled() else None
            staged[key] = (
                self.copies[key],
                resized(source.renderer(), factor),
                (
                    resized_labels(labels, factor)
                    if labels and include_labels
                    else labels.clone() if labels else None
                ),
            )
        if not staged:
            self.restore()
            if not skipped:
                return "No target layers are visible directly on the map."
        else:
            self.canvas.stopRendering()
            for copy, renderer, labels in staged.values():
                copy.setRenderer(renderer)
                if labels is not None:
                    copy.setLabeling(labels)
                copy.triggerRepaint()
            self.originals = {entry[0].id(): self.targets[key] for key, entry in staged.items()}
            self._set_layers([staged[s.id()][0] if s.id() in staged else s for s in visible])
            self.canvas.clearCache()
            self.canvas.refresh()
            self.current = (factor, include_labels)
        self.notice = ""
        if skipped:
            self.notice = (
                "Map preview skips layers with pending edits, style overrides or render groups. Resize still applies to them. "
                + ", ".join(skipped[:3])
            )
            if len(skipped) > 3:
                self.notice += f" and {len(skipped)-3} more"
        return self.notice
