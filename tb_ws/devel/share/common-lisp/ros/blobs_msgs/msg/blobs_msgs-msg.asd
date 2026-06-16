
(cl:in-package :asdf)

(defsystem "blobs_msgs-msg"
  :depends-on (:roslisp-msg-protocol :roslisp-utils :geometry_msgs-msg
               :std_msgs-msg
)
  :components ((:file "_package")
    (:file "Blob" :depends-on ("_package_Blob"))
    (:file "_package_Blob" :depends-on ("_package"))
    (:file "BlobArray" :depends-on ("_package_BlobArray"))
    (:file "_package_BlobArray" :depends-on ("_package"))
  ))