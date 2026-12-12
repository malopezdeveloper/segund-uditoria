"""One-entry layout memo. Geometry is invalidated by displayed facts, not repaints."""
class LayoutCache:
    def __init__(self):self.key=None;self.value=None
    def get(self,key):return self.value if key==self.key else None
    def put(self,key,value):self.key=key;self.value=value
