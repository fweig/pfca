import numpy as np
from scipy.signal import convolve2d

from PyQt5.QtGui import *
from PyQt5.QtCore import *

import copy
import multiprocessing as mp
import multiprocessing.sharedctypes as shared
from ctypes import c_uint32, c_float, c_bool


# color constants
RGB32_PREFIX = 0xFF000000
RGB32_BLACK  = 0x00000000
RGB32_WHITE  = 0x00FFFFFF


class PaddedArray:

    def __init__(self, arr, width, height, dtype=np.int32):
        self.height = height
        self.width = width
        self.maxPadding = min(width, height)
        self.padding = 0
        actualDims = (self.height + self.maxPadding*2,
                self.width + self.maxPadding*2)

        self.raw = arr # access to data with padding
        self.raw.shape = actualDims

        sx, sy, ex, ey = self.indexRange()
        self.data = self.raw[sy:ey, sx:ex]

        self.updatePadding('wrap', 0)


    def updatePadding(self, borderType, borderValue):
        sx, sy, ex, ey = self.indexRange()

        bufTop = self.raw[sy-self.padding:sy, sx:ex]
        bufBot = self.raw[ey:ey+self.padding, sx:ex]
        bufRight = self.raw[sy:ey, ex:ex+self.padding]
        bufLeft   = self.raw[sy:ey, sx-self.padding:sx]
        bufTopLeft   = self.raw[sy-self.padding:sy,sx-self.padding:sx]
        bufTopRight = self.raw[sy-self.padding:sy,ex:ex+self.padding]
        bufBotRight = self.raw[ey:ey+self.padding,ex:ex+self.padding]
        bufBotLeft   = self.raw[ey:ey+self.padding,sx-self.padding:sx]

        if borderType == 'wrap':
            areaBot = self.raw[ey-self.padding:ey, sx:ex]
            np.copyto(bufTop, areaBot)

            areaTop = self.raw[sy:sy+self.padding, sx:ex]
            np.copyto(bufBot, areaTop)

            areaLeft = self.raw[sy:ey, sx:sx+self.padding]
            np.copyto(bufRight, areaLeft)

            areaRight = self.raw[sy:ey, ex-self.padding:ex]
            np.copyto(bufLeft, areaRight)

            areaBotRight = self.raw[ey-self.padding:ey,ex-self.padding:ex]
            np.copyto(bufTopLeft, areaBotRight)

            areaBotLeft = self.raw[ey-self.padding:ey,sx:sx+self.padding]
            np.copyto(bufTopRight, areaBotLeft)

            areaTopLeft = self.raw[sy:sy+self.padding,sx:sx+self.padding]
            np.copyto(bufBotRight, areaTopLeft)

            areaTopRight = self.raw[sy:sy+self.padding,ex-self.padding:ex]
            np.copyto(bufBotLeft, areaTopRight)

        elif borderType == 'value':

            bufTop[:]      = borderValue
            bufBot[:]      = borderValue
            bufRight[:]    = borderValue
            bufLeft[:]     = borderValue
            bufTopLeft[:]  = borderValue
            bufTopRight[:] = borderValue
            bufBotRight[:] = borderValue
            bufBotLeft[:]  = borderValue

        else:
            print("Error: Unknown border type:", borderType)
            assert False


    def updatePaddedArea(self):
        sx, sy, ex, ey = self.indexRange()
        sy -= self.padding
        sx -= self.padding
        ex += self.padding
        ey += self.padding
        self.padded = self.raw[sy:ey, sx:ex]


    def indexRange(self):
        dims = np.array([0, 0, self.width, self.height])
        dims += self.maxPadding
        return dims

    def setPadding(self, pad):
        assert pad >= 0
        assert pad <= self.maxPadding
        self.padding = int(pad)
        self.updatePaddedArea()


class PatternFormation:

    class Parameters:

        def __init__(self):
            self.r1 = 0
            self.r2 = 0
            self.j1 = 0
            self.j2 = 0
            self.h  = 0

        def setR1(self, r1):
            self.r1 = r1

        def setR2(self, r2):
            self.r2 = r2

        def setJ1(self, j1):
            self.j1 = j1

        def setJ2(self, j2):
            self.j2 = j2

        def setH(self, h):
            self.h = h

        def fromShm(self, shm):
            self.r1 = shm.r1.value
            self.r2 = shm.r2.value
            self.j1 = shm.j1.value
            self.j2 = shm.j2.value
            self.h  = shm.h.value

        def toShm(self, shm):
            shm.r1.value = self.r1
            shm.r2.value = self.r2
            shm.j1.value = self.j1
            shm.j2.value = self.j2
            shm.h.value  = self.h

    class SharedMemory:

        def __init__(self, width, height, procn):
            maxPadding = min(width, height)
            paddedWidth  = width + 2 * maxPadding
            paddedHeight = height + 2 * maxPadding
            self.grid = shared.RawArray(c_float, paddedWidth * paddedHeight)
            self.grid = np.frombuffer(self.grid, dtype=c_float)
            assert self.grid.dtype == np.float32
            self.grid = PaddedArray(self.grid, width, height)

            self.image  = shared.RawArray(c_uint32, width * height)
            self.image = np.frombuffer(self.image, dtype=c_uint32)
            assert self.image.dtype == np.uint32
            self.image.shape = (height, width)

            self.r1 = shared.RawValue(c_float, 0)
            self.r2 = shared.RawValue(c_float, 0)
            self.j1 = shared.RawValue(c_float, 0)
            self.j2 = shared.RawValue(c_float, 0)
            self.h  = shared.RawValue(c_float, 0)

            self.updateRate = shared.RawValue(c_float, 0)

            self.running = shared.RawValue(c_bool, True)

            self.startBarrier = mp.Barrier(procn)
            self.convBarrier  = mp.Barrier(procn)
            self.endBarrier   = mp.Barrier(procn)


    class Worker:

        def __init__(self, myId, procn, shm):

            self.id = myId
            self.procn = procn

            self.shm = shm

            self.params = PatternFormation.Parameters()

            self.proc = None

        def fork(self):
            self.proc = mp.Process(target=self._run)
            self.proc.start()

        def join(self):
            if self.proc is not None:
                self.proc.join()

        def _run(self):
            try:
                while self.shm.running:
                    self.step()
            except RuntimeError:
                # received Signal from server process to shutdown
                pass

        def step(self):
            self.shm.startBarrier.wait()

            self.setup()

            updateRate = float(self.shm.updateRate.value)

            # calculate updates
            updateMask = np.random.random(self.myGrid.shape) < updateRate
            conv = convolve2d(self.myPaddedGrid, self.kernel, mode='valid')

            # assert conv.shape == self.myGrid.shape

            self.shm.convBarrier.wait()

            # update shm
            self.myGrid[updateMask] = (self.params.h + conv[updateMask]) > 0
            self.myGrid[updateMask] *= 2
            self.myGrid[updateMask] -= 1

            self.myImage[updateMask] = self.myGrid[updateMask] == 1
            self.myImage[updateMask] *= RGB32_WHITE
            self.myImage[updateMask] += RGB32_PREFIX

            self.shm.endBarrier.wait()

        def setup(self):
            height, width = self.shm.image.shape
            sliceSize = height // self.procn
            sliceStart = self.id * sliceSize
            sliceEnd   = (self.id+1) * sliceSize

            self.myImage = self.shm.image[sliceStart:sliceEnd]

            self.myGrid = self.shm.grid.data[sliceStart:sliceEnd]

            if self.shm.r2.value != self.params.r2 \
                or self.shm.r1.value != self.params.r1 \
                or self.shm.j1.value != self.params.j1 \
                or self.shm.j2.value != self.params.j2:
                    self.params.fromShm(self.shm)

                    self.shm.grid.setPadding(self.params.r2)

                    paddedSliceStart = sliceStart
                    paddedSliceEnd = int(sliceEnd + 2*self.params.r2)
                    self.myPaddedGrid = self.shm.grid.padded[paddedSliceStart:paddedSliceEnd]

                    self.makeKernel()
            else:
                self.params.fromShm(self.shm)


        def makeKernel(self):
            kernelSize = self.params.r2 * 2 + 1
            center = self.params.r2
            r1kernel = self._circularMask(kernelSize, center, self.params.r1)
            r2kernel = self._circularMask(kernelSize, center, self.params.r2)
            r2kernel ^= r1kernel
            self.kernel = self.params.j1 * r1kernel + self.params.j2 * r2kernel
            self.kernel = self.kernel.astype(np.float32)

        def _circularMask(self, size, center, radius):
            X, Y = np.ogrid[:size, :size]
            distFromCenter = np.sqrt((X - center) ** 2  + (Y - center) ** 2)
            return distFromCenter <= radius


    def __init__(self, width=200, height=200, n=4):
        self.shm = self.SharedMemory(width, height, n)

        self.shm.grid.setPadding(1)
        self.shm.grid.data[:] = np.random.choice([1, -1],
                size=self.shm.grid.data.shape).astype(np.float32)

        self.shm.image[:] = RGB32_PREFIX + (self.shm.grid.data == 1) * RGB32_WHITE

        assert height % n == 0
        self.worker = [self.Worker(i, n, self.shm) for i in range(n)]

        for w in self.worker[1:]:
            w.fork()

    def step(self, params, updateRate, borderType, borderValue):
        assert updateRate <= 1
        assert updateRate >= 0
        assert borderValue in [-1, 0, 1]

        params.toShm(self.shm)
        self.shm.updateRate.value = updateRate

        self.shm.grid.setPadding(params.r2)
        self.shm.grid.updatePadding(borderType, borderValue)

        self.worker[0].step()

    def stop(self):
        self.shm.running.value = False
        self.shm.startBarrier.abort()
        for w in self.worker:
            w.join()

    def saveImage(self, fname):
        f = QFile(fname)
        f.open(QIODevice.WriteOnly)
        img = self.asQImage()
        img.save(f, "PNG")

    def asQImage(self):
        height, width = self.shm.image.shape
        img = QImage(self.shm.image, width, height, QImage.Format_RGB32)
        return img
