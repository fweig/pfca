import platform
import time
import threading

from PyQt5.QtCore    import *
from PyQt5.QtGui     import *
from PyQt5.QtWidgets import *

from pfca.ui_main_window import Ui_MainWindow
from pfca.render import PatternFormation


class MainWindow(QWidget):

    IMG_WIDTH  = 192
    IMG_HEIGHT = 192

    TARGET_FPS = 30
    TIME_PER_FRAME = 1 / TARGET_FPS

    PROCESS_NUMS = [1, 2, 4, 8, 12, 16]
    DEFAULT_PROCESS_NUM_INDEX = 0

    BORDER_TYPES = ['wrap', '-1', '0', '1']

    numOfProcessesChanged = pyqtSignal()

    def __init__(self):

        super().__init__()

        assert self.TARGET_FPS > 0
        assert all([self.IMG_HEIGHT % n == 0 for n in self.PROCESS_NUMS])

        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)

        self.ui.r1SpinBox.valueChanged.connect(
                self.ui.r2SpinBox.setMinimum)

        self.ui.r2SpinBox.valueChanged.connect(
                self.ui.r1SpinBox.setMaximum)

        self.setWindowTitle('Pattern Formation')

        self.params = PatternFormation.Parameters()
        self.params.j1 = 1
        self.params.j2 = -0.3
        self.params.r1 = 4
        self.params.r2 = 8
        self.params.h  = 4

        self.updateRate = 0.05

        self.ui.updateRateSpinbox.setValue(self.updateRate)
        self.ui.r1SpinBox.setValue(self.params.r1)
        self.ui.r2SpinBox.setValue(self.params.r2)
        self.ui.j1SpinBox.setValue(self.params.j1)
        self.ui.j2SpinBox.setValue(self.params.j2)
        self.ui.hSpinBox.setValue(self.params.h)

        if platform.system() == 'Windows':
            self.ui.processNumComboBox.addItems(['1'])
        else:
            self.ui.processNumComboBox.addItems([str(x) for x in self.PROCESS_NUMS])

        self.shutdown = False

        self.borderType = 'wrap'
        self.borderValue = -1

        self.render = threading.Event()
        self.renderThreadSleeping = threading.Event()
        self.frameCountStart = 0
        self.frameCount = 0
        self.singleShot = False

        # connect signals/slots
        self.ui.startButton.released.connect(self.toggleImageRender)
        self.ui.resetButton.released.connect(self.reset)
        self.ui.stepButton.released.connect(self.singleStep)
        self.ui.updateRateSpinbox.valueChanged.connect(self.setUpdateRate)
        self.ui.r1SpinBox.valueChanged.connect(self.params.setR1)
        self.ui.r2SpinBox.valueChanged.connect(self.params.setR2)
        self.ui.j1SpinBox.valueChanged.connect(self.params.setJ1)
        self.ui.j2SpinBox.valueChanged.connect(self.params.setJ2)
        self.ui.hSpinBox.valueChanged.connect(self.params.setH)
        self.ui.processNumComboBox.currentIndexChanged.connect(
            self.updateNumOfProcesses)

        self.numOfProcesses = self.PROCESS_NUMS[self.DEFAULT_PROCESS_NUM_INDEX]
        self.ui.processNumComboBox.setCurrentIndex(self.DEFAULT_PROCESS_NUM_INDEX)

        self.updatePatternFormation()
        self.ui.imageWidget.setImage(self.patternFormation.asQImage())

        self.ui.borderTypeComboBox.currentIndexChanged.connect(
            self.updateBorderType)
        self.numOfProcessesChanged.connect(self.reset)


        self.renderThread = threading.Thread(target=self.renderImage, daemon=True)
        self.renderThread.start()

    def closeEvent(self, event):
        self.patternFormation.stop()
        self.shutdown = True
        self.render.set()
        self.renderThread.join()

    def reset(self):
        if self.render.is_set():
            self.toggleImageRender()

        self.patternFormation.stop()

        self.updatePatternFormation()

        self.ui.imageWidget.setImage(self.patternFormation.asQImage())

    def setUpdateRate(self, ur):
        self.updateRate = ur

    def toggleImageRender(self):
        if not self.render.is_set():
            self.singleShot = False
            self.ui.startButton.setText('Stop')
            self.frameCountStart = time.time()
            self.frameCount = 0
            self.render.set()
        else:
            self.render.clear()
            self.renderThreadSleeping.wait()
            self.ui.startButton.setText('Start')
            self.ui.fpsLabel.setText('00')

    def singleStep(self):
        if self.render.is_set():
            self.toggleImageRender()
        self.singleShot = True
        self.render.set()

    def renderImage(self):
        while True:

            self.renderThreadSleeping.set()
            self.render.wait()
            self.renderThreadSleeping.clear()

            if self.shutdown:
                break
            
            start = time.time()
            self.patternFormation.step(self.params, self.updateRate,
                    self.borderType, self.borderValue)
            self.ui.imageWidget.update()

            end = time.time()
            elapsed = end - start

            if self.singleShot:
                self.render.clear()
                self.singleShot = False
            else:
                self.frameCount += 1

                elapsedFrameCount = end - self.frameCountStart

                if elapsedFrameCount >= 1:
                    # remove small measuring error
                    self.frameCount = min(self.frameCount, self.TARGET_FPS)
                    self.ui.fpsLabel.setText('{:2.0f}'.format(self.frameCount))
                    self.frameCount = 0
                    self.frameCountStart = end

                timeUntilNextFrame = self.TIME_PER_FRAME - elapsed
                timeUntilNextFrame = max(timeUntilNextFrame, 0)

                time.sleep(timeUntilNextFrame)

    def updatePatternFormation(self):
        self.patternFormation = PatternFormation(self.IMG_WIDTH, 
                                                 self.IMG_HEIGHT, 
                                                 self.numOfProcesses)

    def updateNumOfProcesses(self, n):
        self.numOfProcesses = self.PROCESS_NUMS[n]
        self.numOfProcessesChanged.emit()

    def updateBorderType(self, n):
        bt = self.BORDER_TYPES[n]
        print(bt)
        if bt == 'wrap':
            self.borderType = 'wrap'
        elif bt == '-1':
            self.borderType = 'value'
            self.borderValue = -1
        elif bt == '0':
            self.borderType = 'value'
            self.borderValue = 0
        elif bt == '1':
            self.borderType = 'value'
            self.borderValue = 1
        else:
            assert False # should never be reached
