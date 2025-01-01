# TODO: make a screen show up, arranged in a 2x2 grid, that will get camera streams and show them. 
# it would be good if it can subscribe to /state topic to retrieve camera ips and ports, they will be
# in the form of RoverComms message, with label RoverComms.PERCEPTION.
# It would be good if it can also publish to /assessments topic, with the same message type. 
# it will be publishing messages that will have start stop camera streams. 