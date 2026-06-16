;; Auto-generated. Do not edit!


(when (boundp 'blobs_msgs::BlobArray)
  (if (not (find-package "BLOBS_MSGS"))
    (make-package "BLOBS_MSGS"))
  (shadow 'BlobArray (find-package "BLOBS_MSGS")))
(unless (find-package "BLOBS_MSGS::BLOBARRAY")
  (make-package "BLOBS_MSGS::BLOBARRAY"))

(in-package "ROS")
;;//! \htmlinclude BlobArray.msg.html
(if (not (find-package "STD_MSGS"))
  (ros::roseus-add-msgs "std_msgs"))


(defclass blobs_msgs::BlobArray
  :super ros::object
  :slots (_header _blobs ))

(defmethod blobs_msgs::BlobArray
  (:init
   (&key
    ((:header __header) (instance std_msgs::Header :init))
    ((:blobs __blobs) ())
    )
   (send-super :init)
   (setq _header __header)
   (setq _blobs __blobs)
   self)
  (:header
   (&rest __header)
   (if (keywordp (car __header))
       (send* _header __header)
     (progn
       (if __header (setq _header (car __header)))
       _header)))
  (:blobs
   (&rest __blobs)
   (if (keywordp (car __blobs))
       (send* _blobs __blobs)
     (progn
       (if __blobs (setq _blobs (car __blobs)))
       _blobs)))
  (:serialization-length
   ()
   (+
    ;; std_msgs/Header _header
    (send _header :serialization-length)
    ;; blobs_msgs/Blob[] _blobs
    (apply #'+ (send-all _blobs :serialization-length)) 4
    ))
  (:serialize
   (&optional strm)
   (let ((s (if strm strm
              (make-string-output-stream (send self :serialization-length)))))
     ;; std_msgs/Header _header
       (send _header :serialize s)
     ;; blobs_msgs/Blob[] _blobs
     (write-long (length _blobs) s)
     (dolist (elem _blobs)
       (send elem :serialize s)
       )
     ;;
     (if (null strm) (get-output-stream-string s))))
  (:deserialize
   (buf &optional (ptr- 0))
   ;; std_msgs/Header _header
     (send _header :deserialize buf ptr-) (incf ptr- (send _header :serialization-length))
   ;; blobs_msgs/Blob[] _blobs
   (let (n)
     (setq n (sys::peek buf ptr- :integer)) (incf ptr- 4)
     (setq _blobs (let (r) (dotimes (i n) (push (instance blobs_msgs::Blob :init) r)) r))
     (dolist (elem- _blobs)
     (send elem- :deserialize buf ptr-) (incf ptr- (send elem- :serialization-length))
     ))
   ;;
   self)
  )

(setf (get blobs_msgs::BlobArray :md5sum-) "744c18883a42d92556f70753b13beeed")
(setf (get blobs_msgs::BlobArray :datatype-) "blobs_msgs/BlobArray")
(setf (get blobs_msgs::BlobArray :definition-)
      "Header header
blobs_msgs/Blob[] blobs

================================================================================
MSG: std_msgs/Header
# Standard metadata for higher-level stamped data types.
# This is generally used to communicate timestamped data 
# in a particular coordinate frame.
# 
# sequence ID: consecutively increasing ID 
uint32 seq
#Two-integer timestamp that is expressed as:
# * stamp.sec: seconds (stamp_secs) since epoch (in Python the variable is called 'secs')
# * stamp.nsec: nanoseconds since stamp_secs (in Python the variable is called 'nsecs')
# time-handling sugar is provided by the client library
time stamp
#Frame this data is associated with
string frame_id

================================================================================
MSG: blobs_msgs/Blob
Header header
uint32 id
geometry_msgs/Point pose


================================================================================
MSG: geometry_msgs/Point
# This contains the position of a point in free space
float64 x
float64 y
float64 z

")



(provide :blobs_msgs/BlobArray "744c18883a42d92556f70753b13beeed")


