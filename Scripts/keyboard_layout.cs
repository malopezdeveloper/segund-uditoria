// Physical key geometry. Scan codes separate the numeric block even with Num Lock off.
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Windows.Forms;
using System.Runtime.InteropServices;
public sealed class AuditKey {
 public string Name;public int Scan;public bool Extended;public float X,Y,W,H;
 public string Id {get{return Scan+":"+Extended;}}
 public AuditKey(string n,int s,float x,float y,float w=1,float h=1,bool e=false){Name=n;Scan=s;X=x;Y=y;W=w;H=h;Extended=e;}
}
public static class ClassicKeyboard {
 public static readonly string[] LayoutNames={"Portátil sin numérico · con tecla < >","Portátil sin numérico · sin tecla < >","Portátil con numérico · con tecla < >","Portátil con numérico · sin tecla < >","Sobremesa completo · con tecla < >","Sobremesa completo · sin tecla < >","Portátil con columna derecha · con tecla < >","Portátil con columna derecha · sin tecla < >"};
 public static List<AuditKey> BuildSelection(int selection){if(selection<0 || selection>=LayoutNames.Length)throw new ArgumentOutOfRangeException("selection");return Build(selection/2,selection%2==0);}
 public static List<AuditKey> Build(int mode){return Build(mode,true);}
 public static List<AuditKey> Build(int mode,bool extraIsoKey){
  List<AuditKey> keys=new List<AuditKey>();bool desktop=mode==2;
  keys.Add(new AuditKey("Esc",1,0,0));for(int i=0;i<12;i++)keys.Add(new AuditKey("F"+(i+1),i<10?59+i:87+i-10,1.5f+i+(desktop?(i/4)*.35f:0),0));
  string[] number={"º","1","2","3","4","5","6","7","8","9","0","'","¡"};for(int i=0;i<number.Length;i++)keys.Add(new AuditKey(number[i],i==0?41:i+1,i,1.3f));keys.Add(new AuditKey("Retroceso",14,13,1.3f,2));
  keys.Add(new AuditKey("Tab",15,0,2.3f,1.5f));string[] upper={"Q","W","E","R","T","Y","U","I","O","P","`","+"};for(int i=0;i<upper.Length;i++)keys.Add(new AuditKey(upper[i],16+i,1.5f+i,2.3f));
  keys.Add(new AuditKey("Intro",28,13.5f,2.3f,1.5f,2));keys.Add(new AuditKey("Bloq Mayús",58,0,3.3f,1.75f));string[] home={"A","S","D","F","G","H","J","K","L","Ñ","´","Ç"};for(int i=0;i<home.Length;i++)keys.Add(new AuditKey(home[i],i<11?30+i:43,1.75f+i*.979f,3.3f,.979f));
  keys.Add(new AuditKey("Mayús",42,0,4.3f,extraIsoKey?1.25f:2.25f));if(extraIsoKey)keys.Add(new AuditKey("< >",86,1.25f,4.3f));string[] lower={"Z","X","C","V","B","N","M",",",".","-"};for(int i=0;i<lower.Length;i++)keys.Add(new AuditKey(lower[i],44+i,2.25f+i,4.3f));keys.Add(new AuditKey("Mayús",54,12.25f,4.3f,2.75f));
  keys.Add(new AuditKey("Ctrl",29,0,5.3f,1.25f));keys.Add(new AuditKey("Win",91,1.25f,5.3f,1.25f,1,true));keys.Add(new AuditKey("Alt",56,2.5f,5.3f,1.25f));keys.Add(new AuditKey("Espacio",57,3.75f,5.3f,5));keys.Add(new AuditKey("AltGr",56,8.75f,5.3f,1.25f,1,true));keys.Add(new AuditKey("Menú",93,10,5.3f,1,1,true));keys.Add(new AuditKey("Ctrl",29,11,5.3f,1.25f,1,true));
  float nav=desktop?15.7f:12.3f;
  keys.Add(new AuditKey("↑",72,nav+1,desktop?4.3f:5.3f,.85f,desktop?1:.48f,true));keys.Add(new AuditKey("←",75,nav,desktop?5.3f:5.82f,.85f,desktop?1:.48f,true));keys.Add(new AuditKey("↓",80,nav+1,desktop?5.3f:5.82f,.85f,desktop?1:.48f,true));keys.Add(new AuditKey("→",77,nav+2,desktop?5.3f:5.82f,.85f,desktop?1:.48f,true));
  if(!desktop)keys.Add(new AuditKey("Supr",83,14.7f,0,1,1,true));
  if(desktop){string[] names={"Insert","Inicio","RePág","Supr","Fin","AvPág"};int[] scans={82,71,73,83,79,81};for(int i=0;i<6;i++)keys.Add(new AuditKey(names[i],scans[i],nav+i%3,1.3f+i/3,1,1,true));keys.Add(new AuditKey("Impr",55,nav,0,1,1,true));keys.Add(new AuditKey("Bloq Despl",70,nav+1,0));keys.Add(new AuditKey("Pausa",69,nav+2,0));}
  if(mode==3){string[] names={"Inicio","RePág","AvPág","Fin"};int[] scans={71,73,81,79};for(int i=0;i<4;i++)keys.Add(new AuditKey(names[i],scans[i],15,1.3f+i,1,1,true));keys.Add(new AuditKey("Impr",55,13.5f,0,1,1,true));}
  if(mode==1 || desktop){float x=desktop?19.5f:15.7f;keys.Add(new AuditKey("Bloq Num",69,x,1.3f,1,1,true));keys.Add(new AuditKey("/",53,x+1,1.3f,1,1,true));keys.Add(new AuditKey("*",55,x+2,1.3f));keys.Add(new AuditKey("−",74,x+3,1.3f));int[] scans={71,72,73,75,76,77,79,80,81};for(int i=0;i<9;i++)keys.Add(new AuditKey((i<3?7+i:i<6?4+i-3:1+i-6).ToString(),scans[i],x+i%3,2.3f+i/3));keys.Add(new AuditKey("+",78,x+3,2.3f,1,2));keys.Add(new AuditKey("Intro",28,x+3,4.3f,1,2,true));keys.Add(new AuditKey("0",82,x,5.3f,2));keys.Add(new AuditKey(",",83,x+2,5.3f));}
  return keys;
 }
 public static string EventToken(int scan,bool extended,int virtualKey){return virtualKey==44?Token(55,true):Token(scan,extended);}
 public static bool ToggleManual(HashSet<string> manual,string id){if(manual.Remove(id))return false;manual.Add(id);return true;}
 public static float Unit(List<AuditKey> keys,int width,int height){float max=15;foreach(AuditKey k in keys)max=Math.Max(max,k.X+k.W);return Math.Min((width-16)/max,(height-16)/6.35f);}
 public static RectangleF Bounds(AuditKey key,float unit){return new RectangleF(8+key.X*unit,8+key.Y*unit,Math.Max(1,key.W*unit-3),Math.Max(1,key.H*unit-3));}
 public static AuditKey Hit(List<AuditKey> keys,int width,int height,Point point){float unit=Unit(keys,width,height);if(unit<1)return null;foreach(AuditKey key in keys)if(Bounds(key,unit).Contains(point))return key;return null;}
 public static string Token(int scan,bool extended){return scan+":"+extended;}
}
public sealed class KeyboardCanvas:Panel {
 public List<AuditKey> Keys=ClassicKeyboard.Build(0);public readonly HashSet<string> Down=new HashSet<string>(),Tested=new HashSet<string>(),Manual=new HashSet<string>();
 public KeyboardCanvas(){DoubleBuffered=true;ResizeRedraw=true;Cursor=Cursors.Hand;}
 protected override void OnMouseClick(MouseEventArgs e){base.OnMouseClick(e);if(e.Button!=MouseButtons.Left)return;AuditKey key=ClassicKeyboard.Hit(Keys,ClientSize.Width,ClientSize.Height,e.Location);if(key==null)return;bool marked=ClassicKeyboard.ToggleManual(Manual,key.Id);AuditTestLog.Write("teclado","Comprobación manual: tecla="+key.Name+"; identidad="+key.Id+"; marcada="+marked);Invalidate();}
 protected override void OnPaint(PaintEventArgs e){base.OnPaint(e);float unit=ClassicKeyboard.Unit(Keys,ClientSize.Width,ClientSize.Height);if(unit<1)return;foreach(AuditKey k in Keys){RectangleF r=ClassicKeyboard.Bounds(k,unit);using(Brush b=new SolidBrush(Down.Contains(k.Id)?Color.Goldenrod:(Tested.Contains(k.Id)||Manual.Contains(k.Id))?Color.SeaGreen:Color.FromArgb(40,58,77)))e.Graphics.FillRectangle(b,r);e.Graphics.DrawRectangle(Pens.SlateGray,r.X,r.Y,r.Width,r.Height);using(Font font=new Font("Segoe UI",Math.Max(6,Math.Min(11,unit*.22f)),FontStyle.Bold))TextRenderer.DrawText(e.Graphics,k.Name+(Manual.Contains(k.Id)?" · M":""),font,Rectangle.Round(r),Color.White,TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter|TextFormatFlags.WordBreak);}}
}
public class KeyboardTestForm:AuditTestForm,IMessageFilter {
 private readonly KeyboardCanvas canvas=new KeyboardCanvas{Dock=DockStyle.Fill};private readonly Timer timer=new Timer();private bool installed,printWasDown;private DateTime pauseUntil;
 [DllImport("user32.dll")] private static extern short GetAsyncKeyState(int virtualKey);
 public KeyboardTestForm():base("Prueba de teclado · distribución clásica"){
  Rectangle screen=Screen.FromPoint(Cursor.Position).WorkingArea;Size=new Size(Math.Min(1300,screen.Width),Math.Min(650,screen.Height));MinimumSize=new Size(Math.Min(700,screen.Width),Math.Min(480,screen.Height));
  ComboBox layout=new ComboBox{Dock=DockStyle.Top,DropDownStyle=ComboBoxStyle.DropDownList};layout.DropDownWidth=550;layout.Items.AddRange(ClassicKeyboard.LayoutNames);layout.SelectedIndex=0;
  TextBox input=new TextBox{Dock=DockStyle.Bottom,Height=88,Multiline=true,AcceptsTab=true,AcceptsReturn=true,Font=new Font("Segoe UI",16)};
  Label info=new Label{Dock=DockStyle.Top,Height=66,Text="Selecciona la distribución física · Amarillo: pulsada · Verde: comprobada · M: manual (clic para marcar/quitar)\r\nEscribe debajo. Las etiquetas muestran una referencia española; elige en la lista la variante sin < > si esa tecla no existe y comprueba los caracteres reales en el cuadro. Fn puede no generar eventos. El texto no se guarda."};
  Resize+=delegate{info.Height=Math.Max(54,TextRenderer.MeasureText(info.Text,info.Font,new Size(Math.Max(100,ClientSize.Width-Padding.Horizontal),int.MaxValue),TextFormatFlags.WordBreak).Height+8);};
  Action updateLayout=delegate{canvas.Keys=ClassicKeyboard.BuildSelection(layout.SelectedIndex);HashSet<string> allowed=new HashSet<string>();foreach(AuditKey key in canvas.Keys)allowed.Add(key.Id);canvas.Down.IntersectWith(allowed);canvas.Tested.IntersectWith(allowed);canvas.Manual.IntersectWith(allowed);canvas.Invalidate();AuditTestLog.Write("teclado","Distribución seleccionada="+ClassicKeyboard.LayoutNames[layout.SelectedIndex]);input.Focus();};
  layout.SelectedIndexChanged+=delegate{updateLayout();};
  Controls.Add(canvas);Controls.Add(input);Controls.Add(layout);Controls.Add(info);
  timer.Interval=50;timer.Tick+=delegate{bool printDown=(GetAsyncKeyState(44)&0x8000)!=0;if(ContainsFocus && printDown && !printWasDown)ObservePrint();printWasDown=printDown;if(!printDown && canvas.Down.Remove(ClassicKeyboard.Token(55,true)))canvas.Invalidate();if(DateTime.UtcNow>=pauseUntil && canvas.Down.Remove(ClassicKeyboard.Token(69,false)))canvas.Invalidate();if(!ContainsFocus && canvas.Down.Count>0){canvas.Down.Clear();canvas.Invalidate();}};
  Shown+=delegate{Application.AddMessageFilter(this);installed=true;printWasDown=(GetAsyncKeyState(44)&0x8000)!=0;timer.Start();input.Focus();};FormClosed+=delegate{if(installed)Application.RemoveMessageFilter(this);timer.Dispose();AuditTestLog.Write("teclado","Teclas físicas observadas="+canvas.Tested.Count+"; confirmadas manualmente="+canvas.Manual.Count+"; sin guardar texto");};
 }
 private void ObservePrint(){string id=ClassicKeyboard.EventToken(0,false,44);if(!canvas.Keys.Exists(delegate(AuditKey k){return k.Id==id;}))return;if(canvas.Tested.Add(id))AuditTestLog.Write("teclado","Impr Pant detectada por evento o estado de tecla");canvas.Down.Add(id);canvas.Invalidate();}
 public bool PreFilterMessage(ref Message message){if(!ContainsFocus)return false;bool down=message.Msg==0x100||message.Msg==0x104;bool up=message.Msg==0x101||message.Msg==0x105;if(!down&&!up)return false;long bits=(long)message.LParam;int scan=(int)((bits>>16)&255);if((int)message.WParam==44){ObservePrint();if(up)canvas.Down.Remove(ClassicKeyboard.Token(55,true));return false;}if(scan==0)return false;if(down && (int)message.WParam==19)pauseUntil=DateTime.UtcNow.AddMilliseconds(200);bool ext=(bits&(1L<<24))!=0;if((int)message.WParam==144)ext=true;else if((int)message.WParam==19)ext=false;string id=ClassicKeyboard.Token(scan,ext);if(!canvas.Keys.Exists(delegate(AuditKey k){return k.Id==id;}))return false;if(down){canvas.Down.Add(id);canvas.Tested.Add(id);}else canvas.Down.Remove(id);canvas.Invalidate();return false;}
}
