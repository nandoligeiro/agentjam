const DEFAULT_ACCENT="#ff8a35";
function luminance(hex:string){
 const channels=[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)/255).map(c=>c<=0.04045?c/12.92:((c+0.055)/1.055)**2.4);
 return channels[0]*0.2126+channels[1]*0.7152+channels[2]*0.0722;
}
export function contrast(a:string,b:string){
 const [x,y]=[luminance(a),luminance(b)].sort((a,b)=>b-a);
 return (x+0.05)/(y+0.05);
}
export function accentTokens(input:string){
 const accent=/^#[0-9a-f]{6}$/i.test(input)?input:DEFAULT_ACCENT;
 const ink=contrast(accent,"#0b0b0d")>=contrast(accent,"#ffffff")?"#0b0b0d":"#ffffff";
 const readable=contrast(accent,"#242428")>=4.5?accent:DEFAULT_ACCENT;
 return {"--brand":accent,"--brand-ink":ink,"--accent":readable};
}
