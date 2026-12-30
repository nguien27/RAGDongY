from pathlib import Path
import json,threading,time,traceback,html
from .backend import source_panel
# Chat UI and persisted history. Retrieval/generation above remain LG06.
import copy,uuid
class Conversations:
 def __init__(self,work):
  self.work=Path(work);self.path=self.work/'conversations.json';self.mutex=threading.RLock();self.data=json.loads(self.path.read_text()) if self.path.exists() else {}
  self.exports=self.work/'exports';self.exports.mkdir(exist_ok=True)
 def save(self):
  temp=self.path.with_suffix('.tmp');temp.write_text(json.dumps(self.data,ensure_ascii=False,indent=2));temp.replace(self.path)
 def new(self):
  with self.mutex:
   key=uuid.uuid4().hex;self.data[key]=dict(id=key,title='Cuộc trò chuyện mới',created=time.time(),updated=time.time(),turns=[]);self.save();return key
 def get(self,key):
  with self.mutex:return copy.deepcopy(self.data[key]) if key in self.data else None
 def choices(self):
  with self.mutex:return [(c['title'],c['id']) for c in sorted(self.data.values(),key=lambda x:x['updated'],reverse=True)]
 def append(self,key,question,answer,sources,status):
  with self.mutex:
   if key not in self.data:key=self.new()
   c=self.data[key]
   if not c['turns']:c['title']=question[:44]+('…' if len(question)>44 else '')
   c['turns'].append(dict(question=question,answer=answer,sources_html=sources,status=status,created=time.time()));c['updated']=time.time();self.save();return key
 def delete(self,key):
  with self.mutex:self.data.pop(key,None);self.save()
 def export(self,key):
  c=self.get(key)
  if c is None:return None
  p=self.exports/(c['id']+'.json');temp=p.with_suffix('.tmp');temp.write_text(json.dumps(c,ensure_ascii=False,indent=2));temp.replace(p);return str(p)

def messages(conv):
 return [m for t in (conv or {}).get('turns',[]) for m in [dict(role='user',content=t['question']),dict(role='assistant',content=t['answer'])]]

CHAT_CSS='''
.gradio-container { max-width:none!important; margin:0!important; padding:0!important; color-scheme:dark; background:#212121!important; color:#ececec!important; font-family:Arial,sans-serif!important; --body-background-fill:#212121; --body-text-color:#ececec; --block-background-fill:#212121; --block-border-color:#383838; --input-background-fill:#303030; --input-text-color:#ececec; --block-label-text-color:#b4b4b4; --background-fill-primary:#212121; --background-fill-secondary:#303030; --border-color-primary:#383838; --button-secondary-background-fill:#303030; --button-secondary-text-color:#ececec; }
#sidebar {background:#171717!important; border-right:1px solid #2f2f2f!important;}
#sidebar .block {background:transparent!important; border-color:transparent!important;}
.brand {padding:14px 4px 22px; color:#f3f3f3; font-size:22px; font-weight:700; letter-spacing:-.6px;}
.brand small {display:block; color:#888; font-size:11px; letter-spacing:1.4px; margin-top:7px; font-weight:500;}
#new-chat button,#new-chat {border-radius:10px!important;}
#chat-list label {border:0!important; background:transparent!important; border-radius:9px!important; padding:10px!important; color:#c9c9c9!important; font-size:13px!important;}
#chat-list label:has(input:checked) {background:#303030!important; color:white!important;}
#chat-list input {display:none!important;}
#workspace {max-width:1000px; margin:0 auto; padding:8px 24px 16px; gap:10px!important;}
.topbar {display:flex; align-items:center; justify-content:space-between; padding:10px 0; border-bottom:1px solid #333; margin-bottom:0;}
.topbar strong {font-size:18px; color:#ececec;}.topbar span {font-size:12px;color:#a3a3a3;}
#chat-window {border:0!important; background:#212121!important; height:calc(100vh - 300px)!important; min-height:360px;}
#chat-window .message {font-size:15px!important; line-height:1.8!important; border:0!important; box-shadow:none!important;}
#chat-window .user {background:#303030!important; border-radius:22px!important; color:#ececec!important;}
#chat-window .bot {background:transparent!important; color:#ececec!important;}
#chat-window .prose,#chat-window p,#chat-window li {color:#ececec!important;}
#chat-window a {color:#7dd3bc!important;}
#composer {background:#303030!important; border:1px solid #424242; border-radius:23px; padding:10px 12px!important; align-items:flex-end;}
#question {border:0!important; box-shadow:none!important; background:transparent!important;}
#question textarea {background:transparent!important; color:#ececec!important; border:0!important; box-shadow:none!important; padding:7px!important; font-size:15px;}
#send-btn {min-width:46px!important; max-width:46px!important; height:46px; border-radius:50%!important; background:#ececec!important; color:#171717!important; font-size:23px; border:0!important;}
#status {font-size:12px; color:#a4a4a4; min-height:24px; padding-left:6px;}
#hint {font-size:11px; text-align:center; color:#929292;}
#source-area {background:#252525!important; border:1px solid #3b3b3b!important; border-radius:12px!important;}
#source-area summary {color:#d2d2d2; padding:10px 4px; cursor:pointer;}#source-area pre {color:#bfbfbf; padding:12px; background:#1b1b1b;border-radius:8px;}
#chat-tools {gap:6px!important;}#chat-tools button {font-size:12px!important; min-width:110px!important;}
footer {display:none!important;}
@media(max-width:700px) {#workspace {padding:8px 10px;}#chat-window {height:calc(100vh - 340px)!important;min-height:280px;}.topbar span {display:none;}}
'''

class ChatUI:
 def __init__(self,bridge):self.bridge=bridge;self.store=Conversations(bridge.service.work)
 def view(self,key):
  import gradio as gr
  c=self.store.get(key);turns=c['turns'] if c else [];choices=[(str(i+1)+'. '+t['question'][:70],str(i)) for i,t in enumerate(turns)]
  return (messages(c),gr.update(choices=self.store.choices(),value=key if c else None),key,turns[-1]['sources_html'] if turns else '<p>Gửi câu hỏi để xem các đoạn tài liệu được truy xuất.</p>',turns[-1]['status'] if turns else 'Sẵn sàng nhận câu hỏi.',gr.update(choices=choices,value=str(len(turns)-1) if turns else None),self.store.export(key),str(self.bridge.service.export()))
 def load(self):
  choices=self.store.choices();key=choices[0][1] if choices else self.store.new();return self.view(key)
 def new(self):return self.view(self.store.new())
 def select(self,key):return self.view(key)
 def delete(self,key):
  self.store.delete(key);return self.load()
 def source(self,key,index):
  c=self.store.get(key)
  if not c or index is None:return ''
  try:return c['turns'][int(index)]['sources_html']
  except (IndexError,ValueError):return ''
 def send(self,question,key):
  question=question.strip()
  if not question:
   yield self.view(key)+('',);return
  if not self.store.get(key):key=self.store.new()
  pending=list(self.view(key));pending[0]=pending[0]+[dict(role='user',content=question),dict(role='assistant',content='Đang tra cứu tài liệu và soạn câu trả lời…')];pending[3]='<p>Đang tra cứu tài liệu…</p>';pending[4]='Đang xử lý câu hỏi…';yield tuple(pending)+('',)
  try:
   answer,sources,status,_=self.bridge.ask(question)
   if not answer:answer=status
  except Exception as e:
   traceback.print_exc()
   # Lưu traceback trong thư mục phiên (không phát hành công khai nội dung câu hỏi).
   error_id='UI-'+uuid.uuid4().hex[:8].upper()
   try:
    folder=self.bridge.service.work/'ui_errors'
    folder.mkdir(parents=True,exist_ok=True)
    record=dict(error_id=error_id,question=question,exception_type=type(e).__name__,message=str(e),traceback=traceback.format_exc(),created=time.time())
    (folder/(error_id+'.json')).write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
   except Exception:
    traceback.print_exc()
   code='OLLAMA' if 'V25_OLLAMA_ERROR' in str(e) else 'MODEL_INCOMPLETE' if 'V25_RESPONSE_INCOMPLETE' in str(e) else type(e).__name__
   answer='Chưa tạo được câu trả lời do lỗi xử lý ('+error_id+'). Vui lòng xem nhật ký để xác định nguyên nhân.'
   sources=''
   status='Lỗi '+code+' · '+error_id+' · Kiểm tra thư mục var/.../ui_errors để xem chi tiết.'
  key=self.store.append(key,question,answer,sources,status);yield self.view(key)+('',)
 def retry(self,key):
  c=self.store.get(key)
  if not c or not c['turns']:
   yield self.view(key)+('',);return
  # Keep the old turn; append the new attempt so no answer is silently lost.
  yield from self.send(c['turns'][-1]['question'],key)

def create_ui(bridge):
 import gradio as gr
 ui=ChatUI(bridge)
 with gr.Blocks(title='RAGDongY — GD09 FIX1') as app:
  current=gr.State(None)
  with gr.Sidebar(label='Cuộc trò chuyện',width=265,elem_id='sidebar'):
   gr.HTML('<div class="brand">◉ RAGDongY<small>HỎI ĐÁP TỪ TÀI LIỆU ĐÔNG Y</small></div>')
   new=gr.Button('＋  Cuộc trò chuyện mới',elem_id='new-chat')
   history=gr.Radio(choices=[],label='Gần đây',elem_id='chat-list',interactive=True)
   delete=gr.Button('Xóa cuộc trò chuyện',size='sm')
   with gr.Accordion('Thông tin hệ thống',open=False):
    gr.Markdown('**Phiên bản:** GD09 FIX1\n\n**Kho tài liệu:** 4 giáo trình · 599 trang\n\n**LLM:** Gemma 3 12B (Ollama)\n\n**Truy xuất:** E5 + BM25 · xếp hạng trang nguồn\n\n**Bằng chứng:** Trích nguyên văn và kiểm tra nguồn\n\nMỗi lượt được tra cứu độc lập. Hãy nhắc lại bệnh hoặc vấn đề khi hỏi tiếp.')
   with gr.Accordion('Lưu cuộc trò chuyện',open=False):
    chat_export=gr.File(label='Cuộc trò chuyện (JSON)',interactive=False)
    backup=gr.File(label='Bản sao phiên và nguồn (ZIP)',interactive=False)
    refresh=gr.Button('Cập nhật bản sao',size='sm')
  with gr.Column(elem_id='workspace'):
   gr.HTML('<div class="topbar"><strong>RAGDongY <span> / GD09 FIX1</span></strong><span>Tra cứu 4 giáo trình Đông y · có nguồn đối chiếu</span></div>')
   chat=gr.Chatbot(label='Trò chuyện',show_label=False,elem_id='chat-window',layout='bubble',buttons=['copy'],feedback_options=[],sanitize_html=True,allow_tags=False,allow_file_downloads=False,placeholder='<div style="text-align:center;padding:80px 12px;color:#cfcfcf"><div style="font-size:38px;margin-bottom:18px">◉</div><h2 style="font-size:26px;font-weight:500">Bạn muốn tìm hiểu điều gì?</h2><p style="color:#999;margin-top:12px">Đặt câu hỏi bằng ngôn ngữ thường ngày.<br>Mở phần nguồn để đối chiếu câu trả lời.</p></div>')
   with gr.Row(elem_id='chat-tools'):
    retry=gr.Button('↻ Trả lời lại',size='sm')
   with gr.Accordion('Nguồn tài liệu',open=False,elem_id='source-area'):
    turn=gr.Dropdown(choices=[],label='Xem nguồn của lượt hỏi',interactive=True)
    sources=gr.HTML('<p>Gửi câu hỏi để xem nguồn tài liệu.</p>')
   status=gr.Markdown('Sẵn sàng nhận câu hỏi.',elem_id='status')
   with gr.Row(elem_id='composer'):
    question=gr.Textbox(label='Câu hỏi',placeholder='Hỏi RAGDongY…',show_label=False,container=False,lines=1,max_lines=5,max_length=1800,scale=12,elem_id='question')
    send=gr.Button('↑',min_width=46,scale=0,elem_id='send-btn')
   gr.HTML('<div id="hint">Hệ thống chỉ hỗ trợ tra cứu tài liệu, không dùng để chẩn đoán hoặc kê đơn. Hãy kiểm tra trích dẫn.</div>')
  outs=[chat,history,current,sources,status,turn,chat_export,backup]
  app.load(ui.load,outputs=outs,concurrency_id='chat',concurrency_limit=1)
  new.click(ui.new,outputs=outs,concurrency_id='chat',concurrency_limit=1)
  history.input(ui.select,inputs=[history],outputs=outs,concurrency_id='chat',concurrency_limit=1)
  delete.click(ui.delete,inputs=[current],outputs=outs,concurrency_id='chat',concurrency_limit=1)
  send.click(ui.send,inputs=[question,current],outputs=outs+[question],concurrency_id='chat',concurrency_limit=1,show_progress='minimal')
  question.submit(ui.send,inputs=[question,current],outputs=outs+[question],concurrency_id='chat',concurrency_limit=1,show_progress='minimal')
  retry.click(ui.retry,inputs=[current],outputs=outs+[question],concurrency_id='chat',concurrency_limit=1,show_progress='minimal')
  turn.input(ui.source,inputs=[current,turn],outputs=[sources],concurrency_id='chat',concurrency_limit=1)
  refresh.click(lambda:str(bridge.service.export()),outputs=[backup],concurrency_id='chat',concurrency_limit=1)
 app.gd08_css=CHAT_CSS;app.gd08_ui=ui
 return app

