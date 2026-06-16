sudo /home/sim/system-service &
sudo modprobe v4l2loopback
gst-launch-1.0 -v videotestsrc pattern=snow ! video/x-raw,width=640,height=480 ! v4l2sink device=/dev/video0  &
sleep 5
/home/sim/mcx_tracking_cam -c /home/sim/Camera/mcx-tracking-cam/config/mcx_tracking_cam.json 

