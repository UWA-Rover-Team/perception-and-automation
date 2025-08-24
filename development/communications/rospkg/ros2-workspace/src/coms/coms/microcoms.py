# import rclpy
# from rclpy.node import Node
# import serial
# import time
# import json

# from std_msgs.msg import String


# class MinimalPublisher(Node):
    
#     def __init__(self,ser):
#         super().__init__('minimal_publisher')
#         self.publisher_ = self.create_publisher(String, 'topic', 10)
#         timer_period = 0.1  # seconds
#         self.timer = self.create_timer(timer_period, self.timer_callback)
#         self.i = 0
#         self.ser=ser
#         self.do=self.waitstart
#         self.get_logger().info('Microcoms started')

#     def timer_callback(self):
#         msg = String()
#         msg.data = 'Hello World: %d' % self.i
#         if self.ser.in_waiting > 0:  # Check if there's data in the buffer
#         # print(ser.read(ser.in_waiting))
#         # lines = "\n"

#             while self.ser.in_waiting > 0:
#                 # 
#                 do=do(do)
#                 self.ser.write("{'topic': 'test', 'datatype': 'test'}".encode('utf-8'))
#                 print("sendi")
#         self.get_logger().info('Publishing: "%s"' % msg.data)
#         self.i += 1

#     def waitstart(self,do):
#         line = self.ser.readline().strip()
#         data_to_send = "GO\n"
#         self.ser.write(data_to_send.encode())
#         print("ln32"+str(line))
#         print("\n")
#         #switch when it is getting the right data
#         if line==b"start":
#             print("ln 20  starting\n")
#             do=self.getdata
#         return do

# ## function for parsing thr right stuff
#     def getdata(self,do):
#         line = self.ser.readline().strip()
#         # print(line)
#         # if line[0]:
#             # print("is string\n")
#         try:
#             data = json.loads(line)
#             print("ln32  "+str(data))
#             self.publisher_.publish(String(data=str(data)))
#             # print("ln34 test")
#             # ser.write(line)#for testing
#             self.ser.reset_input_buffer()
#         except:
#             # data= "notjson"
#             # line = ser.readline()
#             print("ln34  "+str(line))
    
    
    
    
#     # print(data['sensor'])
#     # print(line[1:] )
#     # print("\n")
#         return do
    


# def main(args=None):
        
#     ser = serial.Serial()
#     ser.baudrate = 115200
#     com =input("set Port:").strip()
#     ser.port = com
#     ser.open()
#     time.sleep(2) 
#     rclpy.init(args=args)

#     minimal_publisher = MinimalPublisher()

#     rclpy.spin(minimal_publisher)

#     # Destroy the node explicitly
#     # (optional - otherwise it will be done automatically
#     # when the garbage collector destroys the node object)
#     minimal_publisher.destroy_node()
#     rclpy.shutdown()
#     ser.close()


# if __name__ == '__main__':
#     main()

