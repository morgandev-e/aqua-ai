'use strict';
// Aqua logo as native vector, built from aqua.svg's own paths and gradients (no raster anywhere).
// AquaLogo.draw(ctx,x,y,size): canvas Path2D in the caller's transform; (x,y) is where the logo's core dot sits,
// size is the rendered height. AquaLogo.svg(px): inline <svg> markup for DOM use (crisp at any zoom / DPR).
const AquaLogo=(()=>{
  const P={
    left:"M310 730 C294 695 303 665 326 619 L486 305 C526 232 568 185 626 185 C693 185 731 239 768 307 L795 354 C781 331 759 313 727 306 C681 294 626 330 587 373 C535 421 499 512 448 603 C389 618 336 665 310 730 Z",
    right:"M587 373 C626 330 681 294 727 306 C759 313 781 331 795 354 L923 605 C951 660 967 716 931 754 C909 778 877 792 847 792 C871 787 876 773 866 746 C861 732 853 714 843 692 L715 452 C672 373 632 350 587 373 Z",
    wave:"M310 730 C333 659 415 594 493 597 C581 596 681 660 757 685 C796 699 824 701 843 692 C857 720 868 743 870 760 C875 787 859 798 831 791 C812 787 796 781 781 774 L678 720 C632 696 601 691 565 707 C517 726 466 768 424 782 C375 800 333 777 310 730 Z"
  };
  const G={ // aqua.svg uses gradientUnits=userSpaceOnUse for the ribbons, so these coordinates are exact
    left:[580,190,360,720,[[0,'#a2edf9'],[.46,'#72dff2'],[1,'#38b5d4']]],
    right:[681,301,909,768,[[0,'#006780'],[.38,'#00a0b6'],[.78,'#28d5e3'],[1,'#6cebf3']]],
    wave:[315,696,866,750,[[0,'#009ab1'],[.38,'#14dce5'],[.61,'#14d7df'],[1,'#008da3']]],
    core:[580,468,670,558,[[0,'#00f0f3'],[1,'#00d6e3']]] // objectBoundingBox of the r=45 core circle
  };
  const ANCHOR=[625,513],HEIGHT=640; // the core dot; viewBox height
  let paths=null,dot=null;
  function ready(){if(paths)return;paths={};for(const k in P)paths[k]=new Path2D(P[k]);dot=new Path2D();dot.arc(625,513,45,0,Math.PI*2)}
  function grad(ctx,g){const L=ctx.createLinearGradient(g[0],g[1],g[2],g[3]);for(const [o,c] of g[4])L.addColorStop(o,c);return L}
  function draw(ctx,x,y,size,opts={}){
    if(!(size>0.5))return;ready();
    const s=size/HEIGHT;ctx.save();ctx.translate(x,y);ctx.scale(s,s);ctx.translate(-ANCHOR[0],-ANCHOR[1]);
    if(opts.alpha!=null)ctx.globalAlpha=opts.alpha;
    for(const k of ['left','right','wave']){ctx.fillStyle=opts.mono||grad(ctx,G[k]);ctx.fill(paths[k])}
    ctx.fillStyle=opts.mono||grad(ctx,G.core);ctx.fill(dot);ctx.restore();
  }
  let uid=0;
  function svg(px=40,label='Aqua'){
    const id='aql'+(++uid),stops=g=>g[4].map(([o,c])=>'<stop offset="'+o+'" stop-color="'+c+'"/>').join('');
    const lin=(k,u)=>'<linearGradient id="'+id+k+'" '+(u?'gradientUnits="userSpaceOnUse" x1="'+G[k][0]+'" y1="'+G[k][1]+'" x2="'+G[k][2]+'" y2="'+G[k][3]+'"':'x1="0" y1="0" x2="1" y2="1"')+'>'+stops(G[k])+'</linearGradient>';
    return '<svg class="aqua-logo" xmlns="http://www.w3.org/2000/svg" viewBox="285 170 680 640" width="'+px+'" height="'+Math.round(px*640/680)+'" role="img" aria-label="'+label+'"><defs>'+
      lin('left',1)+lin('right',1)+lin('wave',1)+lin('core',0)+'</defs><path fill="url(#'+id+'left)" d="'+P.left+'"/><path fill="url(#'+id+'right)" d="'+P.right+'"/><path fill="url(#'+id+'wave)" d="'+P.wave+'"/><circle cx="625" cy="513" r="45" fill="url(#'+id+'core)"/></svg>';
  }
  return {draw,svg,ANCHOR,HEIGHT};
})();
