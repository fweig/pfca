from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *


class Canvas(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
        # self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.image = None

    def paintEvent(self, event):
        if self.image is not None:
            painter = QPainter(self)
            painter.drawImage(self.rect(), self.image)

    def setImage(self, img):
        self.image = img
        self.update()
