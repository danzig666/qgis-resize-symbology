import importlib.util
import os, sys
from qgis.core import *
from qgis.gui import QgsMapCanvas
from qgis.PyQt.QtCore import QSize
from qgis.PyQt.QtGui import QIcon

app = QgsApplication([], True)
app.initQgis()
from qgis.PyQt.QtGui import QFontDatabase, QFont

if os.path.isfile("C:/Windows/Fonts/segoeui.ttf"):
    QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    app.setFont(QFont("Segoe UI", 10))
spec = importlib.util.spec_from_file_location("ResizeSymbology", os.path.abspath("__init__.py"))
pkg = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = pkg
spec.loader.exec_module(pkg)
from ResizeSymbology.ResizeSymbology import *

canvas = QgsMapCanvas()
