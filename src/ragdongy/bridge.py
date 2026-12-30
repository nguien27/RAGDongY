import asyncio,threading
class Bridge:
 def __init__(self,service):
  self.service=service;self.loop=asyncio.new_event_loop();self.thread=threading.Thread(target=self.loop.run_forever,daemon=True);self.thread.start()
 def start(self):return asyncio.run_coroutine_threadsafe(self.service.start(),self.loop).result()
 def ask(self,question):return asyncio.run_coroutine_threadsafe(self.service.ask(question),self.loop).result()
 def close(self):
  try:asyncio.run_coroutine_threadsafe(self.service.close(),self.loop).result(timeout=30)
  finally:self.loop.call_soon_threadsafe(self.loop.stop);self.thread.join(timeout=5)

