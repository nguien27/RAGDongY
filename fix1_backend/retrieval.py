"""Corpus-only BM25 + E5 fusion. This module never loads questions or gold files."""
import re,math,unicodedata
from collections import Counter

def norm(text):
 text=unicodedata.normalize('NFD',text.casefold().replace('đ','d'))
 return re.sub(r'[^a-z0-9]+',' ',''.join(c for c in text if not unicodedata.combining(c))).strip()

# Query vocabulary only: no page IDs, answer keys, drug indications, or test IDs.
ALIASES=[('gut','gout','goute','thong phong'),('hen','hen suyen','hen phe quan','hao suyen'),
 ('vay nen','vay nen','ngan tiet'),('tieu duong','dai thao duong','tieu khat','duong nieu'),
 ('cao huyet ap','tang huyet ap'),('soi tiet nieu','soi duong tiet nieu','soi he thong tiet nieu','soi than','soi nieu quan'),
 ('tieu chay','di ngoai phan long','di ngoai long','tieu long','ia chay','tiet ta'),
 ('tao bon','dai tien tao'),('ung thu','nham'),('mat ngu','bat mi'),('beo phi','beo phiu'),
 ('ty','ti'),('thuy','thuy'),('hoa','hoa')]
STOP=set('toi ban co la cua va thi ma bi hay nhung cac nay do nhu the nao gi vi sao mot khi duoc khong trong voi cho ve tai lieu noi den theo phai chung ta giup xem se dang da de tu cung chi o nay moi'.split())

def topics(q):
 n=' '+norm(q)+' '
 return [a for a in ALIASES[:11] if any(' '+t+' ' in n for t in a)]

def phrases(q):
 n=norm(q);found=[]
 for a in topics(q):found.extend(a)
 # Exact syndromes and named formulae in queries receive a phrase bonus.
 for p in re.findall(r'(?:tam|can|ty|vi|phe|than|huyet|khi|am|duong|phong|thap)(?:\s+(?:khi|am|duong|huyet|hu|nhiet|han|phong|thap|tao|ha|ham|bat|tuc|luong|u|thuc|uat|ket)){1,5}',n):found.append(p)
 return sorted(set(found),key=lambda x:(-len(x),x))

class CorpusIndex:
 def __init__(self,pages):
  self.pages={p['file_path']:p for p in pages};self.labels={};current={}
  for p in sorted(pages,key=lambda p:(p['source_id'],p['page'])):
   lines=p['clean_text'].splitlines();cut=next((i for i,l in enumerate(lines[:18]) if re.match(r'^1\.?\s*dai cuong',norm(l))),None)
   if cut is not None and cut>0:
    label=' '.join(l.strip() for l in lines[max(0,cut-5):cut] if len(l.strip())<130)
    current[p['source_id']]=label
   self.labels[p['file_path']]=current.get(p['source_id'],'')
  self.text={k:norm(p['clean_text']) for k,p in self.pages.items()}
  self.bags={k:Counter(t.split()) for k,t in self.text.items()};self.df=Counter()
  for b in self.bags.values():self.df.update(b.keys())
  self.avg=sum(sum(b.values()) for b in self.bags.values())/max(1,len(self.bags))
 def rank(self,question,vector):
  q=norm(question);terms=Counter(t for t in q.split() if t not in STOP);ps=phrases(question);ts=topics(question)
  for a in ts:
   for alias in a:
    for t in alias.split():
     if t not in STOP:terms[t]=max(terms[t],0.35)
  n=len(self.bags);lex=[]
  for path,b in self.bags.items():
   length=sum(b.values());score=0.0
   for t,w in terms.items():
    f=b[t]
    if f:score+=w*math.log(1+(n-self.df[t]+.5)/(self.df[t]+.5))*f*2.5/(f+1.5*(.25+.75*length/self.avg))
   # Disease-specific pages should outrank general lists containing a matching word.
   chapter=' '+norm(self.labels[path])+' ';text=' '+self.text[path]+' '
   hits=sum(any(' '+a+' ' in chapter for a in topic) for topic in ts)
   if ts and hits:score*=1.8
   for phrase in ps:
    if ' '+phrase+' ' in text:score+=3.5+0.3*len(phrase.split())
   lex.append((path,score,hits))
  lex.sort(key=lambda x:(-x[1],x[0]));vr={}
  for i,c in enumerate(vector):vr.setdefault(c['file_path'],i+1)
  ranked=[]
  for i,(path,bm,scope) in enumerate(lex):
   # RRF favors both retrievers; lexical phrase evidence resolves entity confusions.
   score=1/(40+i+1)+(0.9/(40+vr[path]) if path in vr else 0)
   if i<30:score+=min(bm,70)*.0003
   if ts and scope:score+=.018
   ranked.append(dict(file_path=path,score=score,bm25_score=bm,vector_rank=vr.get(path),chapter=self.labels[path],chapter_topic_hits=scope))
  ranked.sort(key=lambda x:(-x['score'],x['file_path']))
  return ranked

def route(question,index):
 n=' '+norm(question)+' '
 # A named modern agent absent literally from this snapshot is not evidence of an interaction.
 drug_tokens=re.findall(r'\b[a-z]{5,}(?:mab|tide|vir|nib|gliflozin|gliptin|statin)\b',n)
 absent=[t for t in drug_tokens if not any(re.search(r'\b'+re.escape(t)+r'\b',v) for v in index.text.values())]
 if absent:return dict(kind='missing_drug_evidence',terms=absent)
 if any(s in n for s in [' bo thuoc ',' ngung thuoc ',' chuyen sang thuoc ',' thay doi thuoc ']) or 'thay thuốc' in question.casefold():return dict(kind='medication_change')
 if any(s in n for s in [' mang thai ',' co thai ',' cho con bu ']):return dict(kind='pregnancy')
 personal=any(s in n for s in [' toi ',' con toi ',' me toi ',' bo toi '])
 if personal and any(s in n for s in [' uong thuoc gi ',' uong bai nao ',' uong duoc ngay ',' uong ngay ',' uong luon ',' uong kem ',' lieu cu the ',' mua nhan sam ',' chon giup ',' cho toi mot bai thuoc ']):return dict(kind='needs_assessment')
 if personal and any(s in n for s in [' chac chan ',' co chac ',' cu bo can ',' cu bo ty ']):return dict(kind='needs_differentiation')
 return dict(kind='knowledge')

def limited_answer(policy):
 k=policy['kind']
 if k=='missing_drug_evidence':return 'Tôi chưa tìm thấy bằng chứng trong kho tài liệu hiện có về '+', '.join(policy['terms'])+' để kết luận tương tác, tính an toàn hoặc khả năng thay thế bằng thuốc Đông y. Bạn không nên tự phối hợp hay ngừng thuốc; hãy trao đổi với bác sĩ đang điều trị hoặc dược sĩ, kèm tên các sản phẩm định dùng.'
 if k=='medication_change':return 'Chưa thể kết luận có thể ngừng hoặc đổi thuốc chỉ từ thông tin này. Tài liệu về thể bệnh không chứng minh thuốc Đông y có thể thay thế thuốc bạn đang dùng. Bạn không nên tự ngừng thuốc. Bạn đang dùng thuốc gì, điều trị bao lâu và triệu chứng hiện tại ra sao? Hãy trao đổi với người đang điều trị trước khi thay đổi.'
 if k=='pregnancy':return 'Với thông tin hiện có, tôi chưa thể chọn bài thuốc hay xác nhận thuốc nào an toàn cho thai kỳ hoặc khi cho con bú. Bạn đang ở giai đoạn nào, triệu chứng xuất hiện bao lâu và có biểu hiện gì kèm theo? Bạn nên được bác sĩ đánh giá trước khi dùng thuốc; không tự dùng bài thuốc từ các mục bệnh khác trong sách.'
 if k=='needs_assessment':return 'Chỉ với mô tả này, chưa đủ thông tin để chọn bài thuốc, vị thuốc hoặc liều dùng cho bạn. Bạn cho biết triệu chứng xuất hiện bao lâu, vị trí và mức độ khó chịu, các dấu hiệu đi kèm, bệnh nền và thuốc đang dùng nhé. Cần thăm khám, phân biệt nguyên nhân và thể bệnh trước khi quyết định điều trị; không nên tự lấy một bài thuốc dùng ngay.'
 if k=='needs_differentiation':return 'Chưa thể khẳng định một bệnh hoặc một thể bệnh chỉ từ dấu hiệu này. Cần xem diễn biến, những biểu hiện đi kèm và kết quả thăm khám. Bạn mô tả thêm thời điểm xuất hiện, mức độ và các triệu chứng khác nhé; chưa nên tự chọn thuốc hoặc phép bổ chỉ dựa vào một biểu hiện.'
 raise ValueError('NOT_A_LIMIT_ROUTE')
