import sys
if sys.prefix == '/usr':
    sys.real_prefix = sys.prefix
    sys.prefix = sys.exec_prefix = '/home/sofia/documents/rover/perception-and-automation/workspaces/base_station/install/autonomous_navigation'
