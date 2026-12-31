"""Produce vector drawings and exact tables in plain LaTeX picture syntax.
Only coordinates used in the artwork are rounded.
"""
from fractions import Fraction as F

def p(x):
    return f'{float(x):.3f}'

class Picture:
    def __init__(self,h):
        self.v=[r'\begingroup\setlength{\unitlength}{1pt}\sffamily\fontsize{8.5}{10}\selectfont',
                r'\begin{picture}(438,'+str(h)+')']
    def at(self,x,y,body):
        self.v.append(r'\put('+p(x)+','+p(y)+'){'+body+'}')
    def text(self,x,y,s,align='c',color='ink'):
        self.at(x,y,r'\makebox(0,0)['+align+r']{\color{'+color+'}'+str(s)+'}')
    def box(self,x,y,w,h,c):
        self.at(x,y,r'\color{'+c+r'}\rule{'+p(w)+'pt}{'+p(h)+'pt}')
    def dot(self,x,y,c='sea',diam=4):
        self.at(x,y,r'\color{'+c+r'}\circle*{'+str(diam)+'}')
    def wire(self,x,y,a,b,c='ink',w=1):
        if x==a:self.box(x-w/2,min(y,b),w,abs(b-y),c)
        elif y==b:self.box(min(x,a),y-w/2,abs(a-x),w,c)
        else:
            self.v.append(r'{\color{'+c+r'}\linethickness{'+p(w)+r'pt}\qbezier'+
                ''.join('('+p(j)+','+p(k)+')' for j,k in [(x,y),((a+x)/2,(b+y)/2),(a,b)])+'}')
    def finish(self):
        return '\n'.join(self.v+[r'\end{picture}\endgroup',''])

def clock(rows):
    g=Picture(132)
    x=lambda t:99+330*t/1000
    for t in [0,340,530,734,1000]:
        g.wire(x(t),14,x(t),113,'grid',.55)
        g.text(x(t),6,str(t))
    g.text(1,6,'Time (ps)','l')
    g.box(x(425),14,x(530)-x(425),99,'mist')
    g.text(x(425)-5,124,r'\textbf{Logic valid}','r','sea')
    g.text(x(425)+1,124,'425--530','l','sea')
    g.wire(x(425),113,x(425),118,'sea')
    g.wire(x(530),113,x(530),118,'sea')
    for j,(name,r) in enumerate(zip(['Selected word','Output reset','Pilot gate','Bank gate'],rows)):
        y=96-j*25
        g.text(1,y+6,name,'l')
        ini,a,b,c,d=r
        edges=sorted([(a,0),(b,1),(c,1),(d,0)])
        pts=[(0,ini),*edges,(1000,ini)]
        for (t,i),(u,k) in zip(pts,pts[1:]):
            if t==u:continue
            g.wire(x(t),y+13*i,x(u),y+13*k,'sea' if j==0 else 'ink',1.35)
    return g.finish()

def column(n,bank):
    # One of the two physical sides. A dot denotes a conducting net.
    g=Picture(114)
    g.box(0,9,114,94,'pale')
    g.text(57,88,r'\textbf{'+str(n)+r' storage cells}')
    g.text(57,69,'Selected node')
    g.text(57,55,'and idle peers')
    g.text(57,26,'Access devices','c','sea')
    g.wire(114,32,256,32,'sea',1.55)
    g.text(179,18,'Bit line','c','sea')
    for x,tag in [(147,'Pilot'),(211,str(bank)+r' in bank')]:
        g.wire(x,32,x,90,'sea',1.2)
        g.dot(x,32)
        g.box(x-27,52,54,18,'mist')
        g.text(x,61,tag)
        g.wire(x-6,90,x+6,90,'ink',1.4)
        g.text(x,100,'Supply')
    g.wire(256,32,256,66,'sea',1.4)
    g.wire(256,66,294,66,'sea',1.4)
    g.text(275,76,'Gate','c','sea')
    g.at(297,66,r'\color{sea}\circle{6}')
    g.wire(300,57,300,75,'ink',1.4)
    g.wire(304,56,304,76,'ink',2.2)
    g.wire(304,74,317,74)
    g.wire(304,58,317,58)
    g.wire(317,74,317,90)
    g.wire(311,90,323,90,'ink',1.4)
    g.text(317,100,'Supply')
    g.wire(317,58,317,10)
    g.wire(310,10,324,10,'ink',1.3)
    g.wire(313,7,321,7,'ink',1)
    g.wire(317,44,424,44,'rust',1.4)
    g.dot(317,44,'rust')
    g.box(296,17,42,17,'peach')
    g.text(317,25,'Reset')
    g.text(330,66,'Sense pMOS','l')
    g.text(421,55,r'\textbf{Output}','r','rust')
    g.wire(392,44,392,28,'rust')
    for y in (28,24):g.wire(384,y,400,y,'rust',1.5)
    g.wire(392,24,392,10,'rust')
    g.wire(385,10,399,10,'ink',1.3)
    g.wire(388,7,396,7)
    g.text(404,25,'Load','l')
    return g.finish()

def levels(pts):
    g=Picture(137)
    x=lambda i:50+22*i
    y=lambda q:22+(float(q)-.8)*291
    g.text(2,128,r'\textbf{Grid lower bound (fC)}','l')
    for j,k in enumerate((420,425)):
        xx=254+85*j
        c='rust' if not j else 'sea'
        g.dot(xx,128,c,5)
        g.text(xx+7,128,str(k)+' ps','l',c)
    for value,tag,c in [(1.10,'1.10','grid'),(.98,'.980','sea'),(.81,'.810','rust')]:
        g.wire(36,y(value),416,y(value),c,.55)
        g.text(30,y(value),tag,'r')
    for i,(a,b) in enumerate(zip(pts[420],pts[425])):
        xx=x(i)
        g.wire(xx,y(a),xx,y(b),'grid',1.3)
        g.dot(xx-1,y(a),'rust',4.6)
        g.dot(xx+1,y(b),'sea',4.6)
        if i%2==0:g.text(xx,14,str(i*5))
    g.text(230,2,r'Lower edge of each temperature band (°C)')
    return g.finish()

def misses(gaps):
    g=Picture(132)
    y=lambda d:44+2.75*d
    g.text(1,126,r'\textbf{Slow point lower bound minus common upper bound (fs)}','l')
    for v in [0,10,20]:
        g.text(20,y(v),str(v),'r')
        g.wire(27,y(v),430,y(v),'ink' if not v else 'grid',.6)
    for j,(k,s) in enumerate(gaps.items()):
        xx=36+13.25*j
        h=float(F(s)*1000)
        c='sea' if h>0 else 'rust'
        g.box(xx-3.3,min(y(0),y(h)),6.6,abs(y(h)-y(0)),c)
        g.dot(xx,y(h),c,3)
        if j in (0,4,9,14,19,24,26,28):
            g.text(xx,7,k,'c',c if j==26 else 'ink')
    g.text(366,25,r'Unresolved','r','rust')
    g.wire(369,24,375,24,'rust',.7)
    return g.finish()

def draw(data,out):
    n,bank=data['net']
    for tag,s in [('clock',clock(data['clock'])),('column',column(n,bank)),
                  ('levels',levels(data['z'])),('corners',misses(data['gaps']))]:
        (out/(tag+'.tex')).write_text(s)
    body=[r'\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}rrrrrrr@{}}\toprule',
          r'End & Target $h$ & Floor on $A$ & Slope & Net & Cost & Spare\\',
          r'ps & mV & mV & fF & mA & fC & fC\\\midrule']
    for row in data['stages']:
        body.append(' & '.join(map(str,row))+r'\\')
    (out/'steps.tex').write_text('\n'.join(body+[r'\bottomrule\end{tabular*}','']))
