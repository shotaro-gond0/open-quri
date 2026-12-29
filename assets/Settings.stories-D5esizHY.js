import{D as S,I as B,c as l,S as y}from"./DesktopSetupPage-CNpdv5eh.js";import"./iframe-B5k_kRX0.js";import"./preload-helper-PPVm8Dsz.js";import"./queryClient-zCaSvuSP.js";import"./useQuery-CX1z3aWo.js";import"./button-xroafd7l.js";import"./index-bko5afPu.js";import"./index-BP1BFjtu.js";import"./bundle-mjs-Bbg69IUi.js";import"./utils-DFkqoX9a.js";import"./dialog-Djm6Y9-k.js";import"./index-CD2ADp01.js";import"./index-g7ow8zBB.js";import"./index-CkMhdNKT.js";import"./index-Dx2L2NQS.js";import"./index-RoMY1wVh.js";import"./index-BH5PnuSC.js";import"./index-1eNne0BO.js";import"./x-Dh8gV8ej.js";import"./createLucideIcon-DTxsXLIK.js";import"./collapsible-DPIMuprS.js";import"./chevron-right-CHGmw4G4.js";import"./badge-DuIwYCPo.js";import"./card-Cahe0iS1.js";import"./input-Cs8qEQOh.js";import"./label-7XmTeNcq.js";import"./index-DtFcFOgf.js";import"./check-C8VUBAk6.js";import"./copy-BViHZHGy.js";import"./index-DClJ_4bj.js";import"./index-B7FqrnAz.js";import"./circle-_muUxSrq.js";import"./sun-DLyTJwnx.js";import"./circle-user-DMC3dJiT.js";const{expect:t,screen:e,userEvent:m}=__STORYBOOK_MODULE_TEST__,$={title:"Components/desktop-setup/Settings",component:S,parameters:{layout:"fullscreen",docs:{description:{component:"デスクトップアプリの設定。サイドバーの下端の、ユーザー名のメニューの「設定」で、学習の画面に重ねて開きます。"}}},args:{page:"settings",bridge:l(y.chatgpt)}},u=g=>async()=>{await m.click(await e.findByRole("button",{name:g})),await t(await e.findByRole("heading",{name:g,level:2})).toBeVisible()},r={},a={args:{bridge:l(y.apiKey)}},o={args:{bridge:l(y.rejected)}},i={args:{bridge:l(y.rejected)},play:async()=>{await m.click(await e.findByRole("button",{name:"ブラウザでサインイン"})),await t(e.getByRole("button",{name:"URLをコピー"})).toBeVisible()}},n={play:async()=>{await m.type(await e.findByLabelText("APIキー"),B),await m.click(e.getByRole("button",{name:"このキーに切り替える"})),await t(await e.findByText(/^API キーが正しくないか/)).toBeVisible()}},s={play:u("手元のフォルダ")},c={play:u("表示")},p={play:u("アカウント")},d={globals:{viewport:{value:"iphoneSE"}},play:async()=>{const w=(await e.findByRole("heading",{name:"AIへの接続",level:2})).closest("section")?.parentElement;await t(window.innerWidth).toBe(375),await t(w?.scrollWidth).toBe(w?.clientWidth),await t(e.getByLabelText("APIキー").clientWidth).toBeGreaterThan(200)}};r.parameters={...r.parameters,docs:{...r.parameters?.docs,source:{originalSource:"{}",...r.parameters?.docs?.source},description:{story:"ChatGPTのプランでつないでいるとき。つないだまま、APIキーに切り替えられます。",...r.parameters?.docs?.description}}};a.parameters={...a.parameters,docs:{...a.parameters?.docs,source:{originalSource:`{
  args: {
    bridge: createDesktopBridge(SETUP_STATUS.apiKey)
  }
}`,...a.parameters?.docs?.source},description:{story:"OpenAIのAPIキーでつないでいるとき。",...a.parameters?.docs?.description}}};o.parameters={...o.parameters,docs:{...o.parameters?.docs,source:{originalSource:`{
  args: {
    bridge: createDesktopBridge(SETUP_STATUS.rejected)
  }
}`,...o.parameters?.docs?.source},description:{story:"期限切れなどで接続が無効になったとき。質問すると設定がひとりでに開き、理由を見せます。",...o.parameters?.docs?.description}}};i.parameters={...i.parameters,docs:{...i.parameters?.docs,source:{originalSource:`{
  args: {
    bridge: createDesktopBridge(SETUP_STATUS.rejected)
  },
  play: async () => {
    await userEvent.click(await screen.findByRole('button', {
      name: 'ブラウザでサインイン'
    }));
    await expect(screen.getByRole('button', {
      name: 'URLをコピー'
    })).toBeVisible();
  }
}`,...i.parameters?.docs?.source},description:{story:"ブラウザでのサインインを待っているとき。違うブラウザで開いた場合のために、URLをコピーできます。",...i.parameters?.docs?.description}}};n.parameters={...n.parameters,docs:{...n.parameters?.docs,source:{originalSource:`{
  play: async () => {
    await userEvent.type(await screen.findByLabelText('APIキー'), INVALID_API_KEY);
    await userEvent.click(screen.getByRole('button', {
      name: 'このキーに切り替える'
    }));
    await expect(await screen.findByText(/^API キーが正しくないか/)).toBeVisible();
  }
}`,...n.parameters?.docs?.source},description:{story:"使えないAPIキーを入れたとき。理由を入力欄のそばに出し、いまの接続は変えません。",...n.parameters?.docs?.description}}};s.parameters={...s.parameters,docs:{...s.parameters?.docs,source:{originalSource:`{
  play: openSection('手元のフォルダ')
}`,...s.parameters?.docs?.source},description:{story:"AIが答えるときに読む、手元のフォルダを選びます。",...s.parameters?.docs?.description}}};c.parameters={...c.parameters,docs:{...c.parameters?.docs,source:{originalSource:`{
  play: openSection('表示')
}`,...c.parameters?.docs?.source},description:{story:"学習の画面の言語と外観を変えます。",...c.parameters?.docs?.description}}};p.parameters={...p.parameters,docs:{...p.parameters?.docs,source:{originalSource:`{
  play: openSection('アカウント')
}`,...p.parameters?.docs?.source},description:{story:"Quriからログアウトします。",...p.parameters?.docs?.description}}};d.parameters={...d.parameters,docs:{...d.parameters?.docs,source:{originalSource:`{
  globals: {
    viewport: {
      value: 'iphoneSE'
    }
  },
  play: async () => {
    const heading = await screen.findByRole('heading', {
      name: 'AIへの接続',
      level: 2
    });
    const pane = heading.closest('section')?.parentElement;
    await expect(window.innerWidth).toBe(375);
    await expect(pane?.scrollWidth).toBe(pane?.clientWidth);
    await expect(screen.getByLabelText('APIキー').clientWidth).toBeGreaterThan(200);
  }
}`,...d.parameters?.docs?.source},description:{story:"ウィンドウを狭くしたとき。設定の種類を上に並べ、中身の幅を保ちます。",...d.parameters?.docs?.description}}};const ee=["ConnectedWithChatGpt","ConnectedWithApiKey","ConnectionRejected","WaitingForSignIn","ApiKeyRefused","Folders","Display","Account","NarrowWindow"];export{p as Account,n as ApiKeyRefused,a as ConnectedWithApiKey,r as ConnectedWithChatGpt,o as ConnectionRejected,c as Display,s as Folders,d as NarrowWindow,i as WaitingForSignIn,ee as __namedExportsOrder,$ as default};
