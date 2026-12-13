-- Disposable Safari Ball test: continue at the Safari entrance, pay, walk to grass, throw one ball.
local OUT=os.getenv('SAFARI_OUT')
local log=io.open(OUT,'w')
local function w(s) log:write(s..'\n') log:flush() end
local function u32(a) return memory.read_u32_le(a,'System Bus') end
local function u8(a) return memory.read_u8(a,'System Bus') end
local frames=0
local function adv() emu.frameadvance(); frames=frames+1 end
local function hold(b,n) for i=1,n do joypad.set({[b]=true}); adv() end end
local function idle(n) for i=1,n do adv() end end
local function sb1() local p=u32(0x03004f58); if p<0x02000000 or p>0x0203ff00 then return nil end; return p end
local function loc() local p=sb1(); if not p then return -1,-1,-1,-1 end; return u8(p+4),u8(p+5),memory.read_s16_le(p,'System Bus'),memory.read_s16_le(p+2,'System Bus') end
local function state(tag) local g,n,x,y=loc(); w(string.format('%s f=%d map=%d.%d pos=%d,%d flags=%08x safari=%d party=%d outcome=%d script=%08x', tag,frames,g,n,x,y,u32(0x02022b60),u8(0x02039c3c),u8(0x02024029),u8(0x02023e8a),u32(0x02023d88))) end
local function done(msg) w('RESULT '..msg); state('final'); client.screenshot(OUT..'.png'); log:close(); client.exit() end
local stable=0
for i=1,400 do
  local g,n,x,y=loc()
  if g==11 and n==0 and x==3 and y==6 then stable=stable+1 else stable=0 end
  if stable>=5 then break end
  if stable==0 and i<=150 then hold('A',4); idle(56) else idle(60) end
end
local g,n=loc(); if not (g==11 and n==0) then done('NOT_AT_ENTRANCE') return end
idle(120); state('entrance')
hold('Up',100); idle(180)
for i=1,18 do hold('A',4); idle(116) end
state('after_pay')
g,n=loc(); if not (g==1 and n==63) then done('NOT_IN_SAFARI') return end
local walk={{'Up',48},{'Left',96},{'Up',32},{'Right',32},{'Left',32},{'Down',32},{'Up',32},{'Right',32},{'Up',48},{'Left',96},{'Down',64},{'Left',48},{'Right',48}}
local inbattle=false
for r=1,6 do
  for _,s in ipairs(walk) do
    hold(s[1],s[2]); idle(60)
    if (u32(0x02022b60) & 0x80)~=0 then inbattle=true break end
  end
  if inbattle then break end
end
if not inbattle then done('NO_SAFARI_BATTLE') return end
idle(900); state('battle_menu')
local before=u8(0x02039c3c)
for k=1,4 do
  hold('A',6)
  for q=1,6 do idle(40); client.screenshot(OUT..'.p'..k..'_'..q..'.png') end
  state('press'..k)
  if u8(0x02039c3c)~=before then break end
  idle(150)
end
for i=1,8 do idle(60); state('t'..i) end
local after=u8(0x02039c3c)
w(string.format('safari balls before=%d after=%d', before, after))
done(after==before and 'REFUSED' or 'THROWN')
