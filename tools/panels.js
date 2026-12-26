// Original LED surface artwork. Re-render with tools/render_art.py.
// Each point is a projected, individually illuminated diode on a curved panel.
function panel(variant, social = false) {
  const canvas = document.createElement("canvas");
  const width = 840, height = 306;
  const dpr = social ? 1200 / width : 2.5;
  canvas.width = Math.round(width * dpr);
  canvas.height = social ? 630 : Math.round(height * dpr);
  const ctx = canvas.getContext("2d");
  const { sin, cos, exp, sqrt, abs, min, max, pow } = Math;
  const clamp = a => min(1, max(0, a));
  let seed = 4709 + variant;
  const random = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  ctx.scale(dpr, dpr);
  const offset = social ? 66 : 0;
  ctx.translate(0, offset);
  const palette = [
    ["#060f25", "#090e24", [29, 75, 255], [28, 198, 255], [130, 64, 255]],
    ["#100921", "#170d26", [100, 57, 248], [255, 88, 158], [83, 156, 255]],
    ["#041323", "#041627", [12, 95, 228], [5, 237, 214], [34, 96, 255]],
  ][variant];
  const gradient = ctx.createLinearGradient(0, 0, width, height);
  gradient.addColorStop(0, palette[0]);
  gradient.addColorStop(1, palette[1]);
  ctx.fillStyle = gradient;
  ctx.fillRect(0,-offset,width,height + 2*offset + 10);
  const rgb = (a, alpha = 1) => 'rgba(' + a.map(n=>Math.round(n)).join(',') + ',' + alpha + ')';
  const mix = (a,b,u) => a.map((n,i)=>n*(1-u) + b[i]*u);
  const glow = (x,y,w,h,color,density) => {
    ctx.save();
    ctx.translate(x,y);
    ctx.scale(w,h);
    const gradient=ctx.createRadialGradient(0,0,0,0,0,1);
    gradient.addColorStop(0, rgb(color, density));
    gradient.addColorStop(.56, rgb(color, density*.28));
    gradient.addColorStop(1, rgb(color,0));
    ctx.fillStyle=gradient;
    ctx.fillRect(-1,-1,2,2);
    ctx.restore();
  };
  glow(630,170,420,290,palette[2],.29);
  glow(758,305,320,160,palette[4],.42);
  glow(580,60,200,130,palette[3],.09);
  const cells = [];
  const wave = (x,r) =>
    163 + 93 * sin(x * .0107 + .58 + .33 * variant + r*.46) +
    50 * sin(x * .0057 - 1.2 + r*.54) + r * 91 + 41*r*cos(x*.011 + 1.5) - 24 * r*r;
  for (let i = 0; i < 184; i++) {
    const x = i * 5.05 + .0057 * i * i;
    for(let j=-31; j<51; j++) {
      const r = j / 26;
      const px = x + 70*r*sin(x*.006 + .1) + r*r*14 - 29;
      const py = wave(x, r);
      if (px < 180 || px>860 || py < -80 || py > 400) continue;
      const phase=x*.016 + r*1.9;
      const brightness = .07 + .7*exp(-pow((r-.07-.32*cos(x*.009))/.46,2)) +
        .38*exp(-pow((r-1.23)/.27,2))+.3*exp(-pow((r+.93)/.19,2));
      const blend = clamp(.5+.5*sin(phase-1.4));
      const blue = mix(palette[2], palette[3], blend);
      const col = mix(blue, palette[4], clamp((x-720)/124 + r*.36));
      const value = clamp((.85+.25*random()) * brightness * clamp((px-230)/280));
      const radius = (.65 + 1.6*value) * (1+.3*sin(phase)) * (.78+ .22*clamp(r+1));
      cells.push([px,py,radius,col,value]);
    }
  }
  ctx.globalCompositeOperation = "lighter";
  for(const [x,y,r,col,k] of cells) {
    if (k>.09) glow(x,y,7*r,6*r,col,k*.115);
    glow(x,y,2.2*r,2.2*r,col,k*.33);
  }
  for(const [x,y,r,col,k] of cells) {
    ctx.fillStyle=rgb(mix(col,[230,254,255],pow(k,3)*.93),k);
    ctx.beginPath();
    ctx.arc(x,y,r,0,Math.PI*2);
    ctx.fill();
  }
  ctx.globalCompositeOperation='source-over';
  const fade = ctx.createLinearGradient(100,0,650,0);
  fade.addColorStop(0,palette[0]);
  fade.addColorStop(.48,palette[0]+'dc');
  fade.addColorStop(.69,palette[0]+'88');
  fade.addColorStop(1,palette[0]+'00');
  ctx.fillStyle=fade;
  ctx.fillRect(0,-offset,width,height+offset*2+10);
  if (social) {
    ctx.fillStyle="#ffffff";
    ctx.font="900 74px Arial";
    ctx.fillText("LEDHOT",54,157);
    ctx.font="bold 28px Microsoft YaHei";
    ctx.fillText("LED 行业资讯与每日简报",58,211);
  }
  return canvas.toDataURL(social ? "image/png" : "image/webp", .935);
}
