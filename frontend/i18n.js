/* NEXUS workspace UI locale layer. Source strings remain Korean; only allowlisted UI copy is translated. */
(function(){
 const dictionaries={"en":{"인증 사용자":"Signed-in user","화면 설정":"Settings","로그아웃":"Sign out","빠른 레이아웃 전환":"Quick layout","디자인 테마":"Design theme","워크스페이스 선택":"Select workspace","샘플 데이터 미리보기":"Preview demo data","새로고침":"Refresh","전 세계 시장의 트렌드 흐름과 국가별 차이를 분석하고, 검증된 기회를 선택해 AI Content Studio로 연결합니다.":"Explore global market trends, compare countries, and send validated opportunities to AI Content Studio.","관측 시장":"Markets observed","실제 수집 신호":"Signals collected","관측 출처":"Sources observed","글로벌 트렌드 탐색 →":"Explore global trends →","국가별 트렌드 탐색":"Country & Trend Discovery","콘텐츠 제작":"Create content","검토 및 승인":"Review & Approval","게시 및 계정":"Publishing & Accounts","성과 분석":"Performance Analytics","운영 및 자동화":"Operations & Automation","설정":"Settings","대시보드":"Dashboard","발견":"Discovery","AI 콘텐츠 스튜디오":"AI Content Studio","검토":"Review","게시":"Publishing","분석":"Analytics","운영":"Operations","워크스페이스 설정":"Workspace Settings","제목":"Title","대본":"Script","장면 구성":"Scenes","음성":"Voice","음성 미리듣기":"Preview voice","더빙 언어":"Dubbing language","더빙 대본":"Dubbing script","더빙 생성":"Generate dubbing","자막":"Subtitles","자막 언어":"Subtitle language","자막 트랙 추가":"Add subtitle track","미디어 업로드":"Upload media","큐 추가":"Add cue","자막 파일 가져오기":"Import subtitles","음성 인식":"Speech recognition","자막 생성":"Generate subtitles","자막 내보내기":"Export subtitles","프로젝트 저장":"Save project","예약 게시":"Schedule publishing","계정 연결":"Connect account","계정 관리":"Manage accounts","저장":"Save","취소":"Cancel","초안":"Draft","승인 대기":"Pending approval","승인":"Approve","반려":"Reject","다시 시도":"Retry","국가":"Country","카테고리":"Category","출처":"Source","점수":"Score","변화":"Change","검색":"Search","필터":"Filter","전체":"All","일간":"Daily","주간":"Weekly","샘플":"Demo","실제 데이터":"Live data","아직 데이터가 없습니다.":"No data yet.","데이터를 불러오는 중입니다.":"Loading data…","서버 저장은 실패했습니다:":"Server save failed:","설정이 계정과 워크스페이스에 저장되었습니다. 다른 기기에서도 복원됩니다.":"Settings saved to your account and workspace. They will sync across devices.","브라우저 임시 저장은 유지했습니다.":"Your local browser copy was kept.","로그인 화면으로 이동":"Go to sign-in","NEXUS STUDIO PRO를 준비하고 있습니다…":"Preparing NEXUS STUDIO PRO…"},"ja":{"인증 사용자":"ログインユーザー","화면 설정":"設定","로그아웃":"ログアウト","빠른 레이아웃 전환":"レイアウト切替","디자인 테마":"デザインテーマ","워크스페이스 선택":"ワークスペースを選択","샘플 데이터 미리보기":"デモデータを表示","새로고침":"更新","전 세계 시장의 트렌드 흐름과 국가별 차이를 분석하고, 검증된 기회를 선택해 AI Content Studio로 연결합니다.":"世界の市場トレンドと国ごとの違いを分析し、有望な機会をAI Content Studioにつなげます。","관측 시장":"観測市場","실제 수집 신호":"収集シグナル","관측 출처":"観測ソース","글로벌 트렌드 탐색 →":"グローバルトレンドを探索 →","국가별 트렌드 탐색":"国別トレンド探索","콘텐츠 제작":"コンテンツ制作","검토 및 승인":"レビューと承認","게시 및 계정":"公開とアカウント","성과 분석":"パフォーマンス分析","운영 및 자동화":"運用と自動化","설정":"設定","대시보드":"ダッシュボード","발견":"探索","AI 콘텐츠 스튜디오":"AIコンテンツスタジオ","검토":"レビュー","게시":"公開","분석":"分析","운영":"運用","워크스페이스 설정":"ワークスペース設定","제목":"タイトル","대본":"台本","장면 구성":"シーン構成","음성":"音声","음성 미리듣기":"音声をプレビュー","더빙 언어":"吹き替え言語","더빙 대본":"吹き替え台本","더빙 생성":"吹き替えを生成","자막":"字幕","자막 언어":"字幕言語","자막 트랙 추가":"字幕トラックを追加","미디어 업로드":"メディアをアップロード","큐 추가":"キューを追加","자막 파일 가져오기":"字幕ファイルを読み込む","음성 인식":"音声認識","자막 생성":"字幕を生成","자막 내보내기":"字幕を書き出す","프로젝트 저장":"プロジェクトを保存","예약 게시":"公開予約","계정 연결":"アカウントを接続","계정 관리":"アカウント管理","저장":"保存","취소":"キャンセル","초안":"下書き","승인 대기":"承認待ち","승인":"承認","반려":"却下","다시 시도":"再試行","국가":"国","카테고리":"カテゴリ","출처":"ソース","점수":"スコア","변화":"変化","검색":"検索","필터":"フィルター","전체":"すべて","일간":"日次","주간":"週次","샘플":"デモ","실제 데이터":"実データ","아직 데이터가 없습니다.":"データはまだありません。","데이터를 불러오는 중입니다.":"データを読み込み中…","서버 저장은 실패했습니다:":"サーバーへの保存に失敗しました:","설정이 계정과 워크스페이스에 저장되었습니다. 다른 기기에서도 복원됩니다.":"設定をアカウントとワークスペースに保存しました。他のデバイスにも同期されます。","브라우저 임시 저장은 유지했습니다.":"ブラウザー内の保存データは保持されています。","로그인 화면으로 이동":"ログイン画面へ","NEXUS STUDIO PRO를 준비하고 있습니다…":"NEXUS STUDIO PROを準備しています…"}};
 const localeNames={ko:'한국어',en:'English',ja:'日本語'};
 const translatedNodes=new WeakMap();
 let activeLocale='ko',observer=null,applying=false;
 function translateNode(node){
  if(!node||node.nodeType!==Node.TEXT_NODE)return;
  const parent=node.parentElement;
  if(!parent||/^(SCRIPT|STYLE|TEXTAREA|INPUT|OPTION)$/i.test(parent.tagName)||parent.closest('[data-no-translate]'))return;
  let state=translatedNodes.get(node);
  if(!state){state={source:node.nodeValue,last:node.nodeValue};translatedNodes.set(node,state)}
  else if(node.nodeValue!==state.last){state.source=node.nodeValue}
  const next=activeLocale==='ko'?state.source:(dictionaries[activeLocale]?.[state.source]||state.source);
  if(node.nodeValue!==next){state.last=next;node.nodeValue=next}else state.last=next;
 }
 function apply(root=document){
  if(applying)return;applying=true;
  const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
  let node;while((node=walker.nextNode()))translateNode(node);
  if(root.nodeType===Node.ELEMENT_NODE){
   for(const attr of ['title','placeholder','aria-label']){
    const value=root.getAttribute(attr);
    if(value&&dictionaries[activeLocale]?.[value])root.setAttribute(attr,dictionaries[activeLocale][value]);
    else if(value&&activeLocale==='ko'&&root.dataset['source'+attr.replace(/(^|-)(.)/g,(_,a,b)=>b.toUpperCase())])root.setAttribute(attr,root.dataset['source'+attr.replace(/(^|-)(.)/g,(_,a,b)=>b.toUpperCase())]);
   }
   root.querySelectorAll('[title],[placeholder],[aria-label]').forEach(el=>{
    for(const attr of ['title','placeholder','aria-label']){
     const source=el.dataset['localeSource'+attr.replace(/(^|-)(.)/g,(_,a,b)=>b.toUpperCase())]||el.getAttribute(attr);
     if(!el.dataset['localeSource'+attr.replace(/(^|-)(.)/g,(_,a,b)=>b.toUpperCase())])el.dataset['localeSource'+attr.replace(/(^|-)(.)/g,(_,a,b)=>b.toUpperCase())]=source;
     el.setAttribute(attr,activeLocale==='ko'?source:(dictionaries[activeLocale]?.[source]||source));
    }
   });
  }
  applying=false;
 }
 function setLocale(locale){
  activeLocale=['ko','en','ja'].includes(locale)?locale:'ko';
  document.documentElement.lang=activeLocale;
  apply(document.body||document);
  document.dispatchEvent(new CustomEvent('nexus:localechange',{detail:{locale:activeLocale}}));
  return activeLocale;
 }
 window.NEXUS_I18N={setLocale,getLocale:()=>activeLocale,apply,localeNames};
 document.addEventListener('DOMContentLoaded',()=>{apply();observer=new MutationObserver(records=>{for(const record of records){if(record.type==='characterData')translateNode(record.target);record.addedNodes.forEach(node=>{if(node.nodeType===Node.TEXT_NODE)translateNode(node);else if(node.nodeType===Node.ELEMENT_NODE)apply(node)})}});observer.observe(document.body,{childList:true,subtree:true,characterData:true})});
})();