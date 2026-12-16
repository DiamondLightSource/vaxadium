"""
Created on 7 Nov 2018

@author: Timothy Spain
"""

import math

import numpy as np

from ..constants import KEYS


def vectors_from_pyfai(ai):
    """The detector origin (in m) and the basis vectors ui and uk, in the vaxadium
    lab frame, for a pyFAI geometry.

    ui is the direction of increasing x pixel index and uk is the detector normal,
    pointing out of the sensitive side.
    """
    rotation = ai.rotation_matrix()
    ui = -rotation[0]
    uk = -rotation[2]
    corners = np.array(ai.calc_pos_zyx(corners=True))
    origin = corners[::-1, -1, -1, 2]
    return origin, ui, uk


class Detector(object):
    """
    Detector pixel locations in 3d space, pixel solid angle and general parameters
    """

    def __init__(self, params):
        """
        Constructor
        """
        self.apply_params(params)

    def __repr__(self):
        return object.__repr__(self) + str(self.__dict__)

    def apply_params(self, params):
        # Detector distance in mm
        if KEYS.DETECTOR_DISTANCE in params:
            self.distance = params[KEYS.DETECTOR_DISTANCE]

        # Pixel size in mm
        if KEYS.PIXEL_SIZES in params:
            self.pixel_size = params[KEYS.PIXEL_SIZES]

        # Number of pixels in x and y
        if KEYS.PIXEL_NUMBERS in params:
            self.n_pixels = params[KEYS.PIXEL_NUMBERS]

        # Detector origin as a three-element numpy array
        if KEYS.DETECTOR_ORIGIN in params:
            self.origin = np.array(params[KEYS.DETECTOR_ORIGIN])

        # Basis vectors: uk is the normal, pointing out of the sensitive side
        # of the detector plane
        if KEYS.DETECTOR_UK in params:
            self.uk = np.array(params[KEYS.DETECTOR_UK])
        # ui is the direction of increasing x pixel index
        if KEYS.DETECTOR_UI in params:
            self.ui = np.array(params[KEYS.DETECTOR_UI])

        if hasattr(self, "ui") and hasattr(self, "uk"):
            self.calculate_uj()

        # Detector thickness in mm
        if KEYS.DETECTOR_THICKNESS in params:
            self.thickness = params[KEYS.DETECTOR_THICKNESS]

        # Detector material in a format xraydb understands
        if KEYS.DETECTOR_MATERIAL in params:
            self.material = params[KEYS.DETECTOR_MATERIAL]

        # Detector material density in g/cm³
        if KEYS.DETECTOR_DENSITY in params:
            self.density = params[KEYS.DETECTOR_DENSITY]

    @property
    def sensor(self):
        sensor = {}
        sensor[KEYS.DETECTOR_MATERIAL] = self.material
        sensor[KEYS.DETECTOR_THICKNESS] = self.thickness
        sensor[KEYS.DETECTOR_DENSITY] = self.density
        return sensor

    # Return the lab-frame position of the origin (top-left) of pixel i, j
    # Fractional indices can be used to obtain other points in the pixel
    def get_pixel_position(self, i, j):
        if hasattr(self, "uj"):
            self.calculate_uj()
        return (
            self.origin
            + i * self.pixel_size[0] * self.ui
            - j * self.pixel_size[1] * self.uj
        )

    # The solid angle projected by the pixel at position i, j
    def get_solid_angle(self, i, j):
        position = self.get_pixel_position(math.trunc(i) + 0.5, math.trunc(j) + 0.5)
        distance = np.sqrt(position.dot(position))
        face_on_solid_angle = self.pixel_size[0] * self.pixel_size[1] / distance**2
        solid_angle = face_on_solid_angle * self.angular_projection_from_position(
            position
        )
        return solid_angle

    # Calculate the uj unit vector from ui and uk
    def calculate_uj(self):
        self.uj = np.cross(self.uk, self.ui)

    # Angular projection of an element parallel to the detector at location (i, j)
    def angular_projection(self, i, j):
        position = self.get_pixel_position(math.trunc(i) + 0.5, math.trunc(j) + 0.5)
        return self.angular_projection_from_position(position)

    # Angular projection of an element parallel to the detector at the given vector
    # position
    def angular_projection_from_position(self, position):
        distance = np.sqrt(position.dot(position))
        angular_projection = (
            -position.dot(self.uk) / distance
        )  # negate because uk points out of the detection plane
        return angular_projection

    # Returns an nx × ny × 3 array of the unit length direction of each pixel
    def get_target_directions(self):
        dirs = np.zeros(self.n_pixels, dtype=(float, 3))
        for i in range(self.n_pixels[0]):
            for j in range(self.n_pixels[1]):
                if i % 10 == 0 and j % 10 == 0:
                    print("Directing pixel (", i, ", ", j, ")")
                direc = self.get_pixel_position(i, j)
                dirs[i, j] = direc / np.linalg.norm(direc)

        return dirs
