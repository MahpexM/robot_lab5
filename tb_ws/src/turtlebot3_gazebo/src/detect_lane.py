#!/usr/bin/env python3

import motorcortex
import time

import numpy as np
import cv2
import rospy
from std_msgs.msg import UInt8, Float64
from time import sleep
from sensor_msgs.msg import Image
from cv_bridge import CvBridge
class DetectLane():
    def __init__(self):
        self.hue_white_l = 0
        self.hue_white_h = 25
        self.saturation_white_l = 0
        self.saturation_white_h = 36
        self.lightness_white_l = 180
        self.lightness_white_h = 255

        self.hue_yellow_l = 27
        self.hue_yellow_h = 41
        self.saturation_yellow_l = 130
        self.saturation_yellow_h = 255
        self.lightness_yellow_l = 160
        self.lightness_yellow_h = 255 
        self.top_x = 150
        self.top_y = 80
        self.bottom_x = 320
        self.bottom_y = 240
        self.pixel_step = 10
        # self.parameter_tree = motorcortex.ParameterTree()
        # self.motorcortex_types = motorcortex.MessageTypes()
        self.skip = 0
        self.error_pub = rospy.Publisher("/error_lane", Float64, queue_size = 5)
        self.error_img_pub = rospy.Publisher("/lane/image", Image, queue_size = 5)
        self.bridge = CvBridge()
        self.sub = rospy.Subscriber("/camera/image", Image, self.cbFindLane)
        # self.req, self.sub = motorcortex.connect("ws://127.0.0.1:5558:5557", self.motorcortex_types, self.parameter_tree,
                                       # certificate="/home/sim/tb_ws/src/turtlebot3_gazebo/src/motorcortex.crt", timeout_ms=10000,
                                       # login="root", password="vectioneer")

        # subscription = sub.subscribe(["root/Comm_task/utilization_max",
        #                               "root/Control/Camera/fameCounter"], "test", 1)
        # subscription.get()
        # self.subscription1 = self.sub.subscribe(["root/Comm_task/utilization_max",
                                       # "root/Processing/image"], "camera", 1)
        # subscription1.get()
        # subscription.notify(lambda a : newVal(a, 0))
        # self.subscription1.notify(lambda a : self.cameraVal(a, 1))

    # def cameraVal(self, val, id):
        # self.cbFindLane(val[1].value)

    def cbFindLane(self, image_msg):
        try:
            if self.skip < 10:
                self.skip+=1
                return
            else:
            	self.skip = 0
            # cv_image_original = cv2.imdecode(np.frombuffer(image_msg, np.uint8), -1)
            cv_image_original = self.bridge.imgmsg_to_cv2(image_msg, 'bgr8')
            pts_src = np.array([[320 - self.top_x, 240 - self.top_y], [320 + self.top_x, 240 - self.top_y], 
                [320 + self.bottom_x, 240 + self.bottom_y], [320 - self.bottom_x, 240 + self.bottom_y]])

        # selecting 4 points from image that will be transformed
            pts_dst = np.array([[0, 0], [640, 0], [640, 480], [0, 480]])
            # for point in pts_src:
                # cv2.circle(cv_image_original, (point[0], point[1]), 5, (0,0,255), -1)
            h, status = cv2.findHomography(pts_src, pts_dst)
            cv_image_homography = cv2.warpPerspective(cv_image_original, h, (640, 480))
            # self.error_img_pub.publish(self.bridge.cv2_to_imgmsg(cv_image_original, 'bgr8'))            
            cv_image_original = cv_image_homography
            cv_image_original = cv2.GaussianBlur(cv_image_original, (5, 5), 0)
            cv_image_homography = cv_image_original#homography(cv_image_original)
            yel, yellow_array =self. mask_yellow(cv_image_homography)
            wh, white_array = self.mask_white(cv_image_homography)
            detected = cv2.add(yel, wh)
            #cv2.imshow("img", detected)
            #cv2.waitKey(0)
            error = self.calculate_error(yellow_array, white_array)
            msg = Float64()
            msg.data = error
            self.error_pub.publish(msg)
            self.error_img_pub.publish(self.bridge.cv2_to_imgmsg(detected, 'bgr8'))
            # print(error)
        except Exception as e:
            print(e)
            
    def mask_yellow(self,img):
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)

        Hue_l = self.hue_yellow_l
        Hue_h = self.hue_yellow_h
        Saturation_l = self.saturation_yellow_l 
        Saturation_h = self.saturation_yellow_h
        Lightness_l = self.lightness_yellow_l
        Lightness_h = self.lightness_yellow_h
        # define range of yellow color in HSV
        lower_yellow = np.array([Hue_l, Saturation_l, Lightness_l])
        upper_yellow = np.array([Hue_h, Saturation_h, Lightness_h])
        # Threshold the HSV image to get only yellow colors
        mask = cv2.inRange(hsv, lower_yellow, upper_yellow)
        # Bitwise-AND mask and original image
        res = cv2.bitwise_and(img, img, mask = mask)
        fraction_num = np.count_nonzero(mask)
        point_arr = []
        stop_flag = False
        if fraction_num > 50:
            k = 2
            jold = 0
            for i in range(mask.shape[0]-1,0,-self.pixel_step):
                if stop_flag == True:
                    break
                for j in range(0,mask.shape[1],self.pixel_step):
                    if mask[i,j] > 0:
                        point_arr.append([j,i])
                        k+=1
                        if abs(j-jold) > 40 and k > 1:
                            point_arr.pop()
                            stop_flag = True
                        jold = j
                        break
            if(len(point_arr) > 0):
                point_before = point_arr[0]
                for point in point_arr:
                    res = cv2.line(res, (point[0], point[1]), (point_before[0],point_before[1]), (0,0,255),8)
                    point_before = point
        return res, point_arr
        

    def mask_white(self,img):
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        Hue_l = self.hue_white_l
        Hue_h = self.hue_white_h 
        Saturation_l = self.saturation_white_l
        Saturation_h = self.saturation_white_h
        Lightness_l = self.lightness_white_l
        Lightness_h = self.lightness_white_h
        # define range of yellow color in HSV
        lower_white = np.array([Hue_l, Saturation_l, Lightness_l])
        upper_white = np.array([Hue_h, Saturation_h, Lightness_h])
        # Threshold the HSV image to get only yellow colors
        mask = cv2.inRange(hsv, lower_white, upper_white)
        # Bitwise-AND mask and original image
        res = cv2.bitwise_and(img, img, mask = mask)
        # res = img
        fraction_num = np.count_nonzero(mask)
        point_arr = []
        stop_flag = False
        if fraction_num > 50:
            k = 0
            jold = 0
            for i in range(mask.shape[0]-1,0,-self.pixel_step):
                if stop_flag == True:
                    break
                for j in range(mask.shape[1]-1,0,-self.pixel_step):
                    if mask[i,j] > 0:
                        point_arr.append([j,i])
                        k+=1
                        if abs(j-jold) > 40 and k > 1:
                            point_arr.pop()
                            stop_flag = True
                        jold = j
                        break
            if len(point_arr) > 0:
                point_before = point_arr[0]
                for point in point_arr:
                    res = cv2.line(res, (point[0], point[1]), (point_before[0],point_before[1]), (0,0,255),8)
                    point_before = point
        return res, point_arr
        
    def calculate_error(self,yellow_array, white_array):
        stop_sign = False
        error_yell = 0
        error_white = 0
        weight = 0
        i = 1
        for yel in yellow_array:
            #when yel[2] = 600 then weight = 0 and if yel[2] = 0 wheight = 1
            weight = yel[1]*0.0017 + 1
            if(stop_sign == False):
                error_yell = weight*(30 - yel[0]) + error_yell
            else:
                error_yell = 0
            i+=1
        error_yell = error_yell/i
        for white in white_array:
            weight = white[1]*0.0017 + 1
            if(stop_sign == False):
                error_white = weight*(610 - white[0]) + error_white
            else:
                error_white = weight*(270 - white[0]) + error_white
            i+=1
        error_white = error_white/i
        # print("white "+ str(error_white) + " yellow "+ str(error_yell))
        if abs(error_white) < 20:
            return error_yell
        elif abs(error_yell) < 20:
            return error_white
        else:
            return (error_white + error_yell)/2

    def main(self):
        while not rospy.is_shutdown():
            rospy.spin()
        # self.req.close()
        # self.sub.close()

if __name__ == '__main__':
    rospy.init_node('detect_lane')
    node = DetectLane()
    node.main()
