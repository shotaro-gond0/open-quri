import{D as m,c as s,S as p}from"./DesktopSetupPage-CNpdv5eh.js";import"./iframe-B5k_kRX0.js";import"./preload-helper-PPVm8Dsz.js";import"./queryClient-zCaSvuSP.js";import"./useQuery-CX1z3aWo.js";import"./button-xroafd7l.js";import"./index-bko5afPu.js";import"./index-BP1BFjtu.js";import"./bundle-mjs-Bbg69IUi.js";import"./utils-DFkqoX9a.js";import"./dialog-Djm6Y9-k.js";import"./index-CD2ADp01.js";import"./index-g7ow8zBB.js";import"./index-CkMhdNKT.js";import"./index-Dx2L2NQS.js";import"./index-RoMY1wVh.js";import"./index-BH5PnuSC.js";import"./index-1eNne0BO.js";import"./x-Dh8gV8ej.js";import"./createLucideIcon-DTxsXLIK.js";import"./collapsible-DPIMuprS.js";import"./chevron-right-CHGmw4G4.js";import"./badge-DuIwYCPo.js";import"./card-Cahe0iS1.js";import"./input-Cs8qEQOh.js";import"./label-7XmTeNcq.js";import"./index-DtFcFOgf.js";import"./check-C8VUBAk6.js";import"./copy-BViHZHGy.js";import"./index-DClJ_4bj.js";import"./index-B7FqrnAz.js";import"./circle-_muUxSrq.js";import"./sun-DLyTJwnx.js";import"./circle-user-DMC3dJiT.js";const{expect:a,screen:e,userEvent:c}=__STORYBOOK_MODULE_TEST__,Y={title:"Components/desktop-setup/Setup",component:m,parameters:{layout:"fullscreen",docs:{description:{component:"デスクトップアプリを初めて起動したときの準備。Quriへのログイン、AIへの接続の順に1つずつ見せます。"}}},args:{page:"setup",bridge:s(p.signedOut)}},t={},r={play:async()=>{await c.click(await e.findByRole("button",{name:"ブラウザでログイン"})),await a(e.getByText(/QURI-1234 であることを確かめて/)).toBeVisible()}},i={args:{bridge:s(p.signedIn)}},o={args:{bridge:s(p.signedIn)},play:async()=>{await c.click(await e.findByRole("button",{name:"ブラウザでサインイン"})),await a(e.getByRole("button",{name:"URLをコピー"})).toBeVisible(),await a(document.documentElement.scrollWidth).toBeLessThanOrEqual(window.innerWidth)}},n={args:{bridge:s(p.signedIn)},play:async()=>{await c.click(await e.findByRole("radio",{name:"OpenAIのAPIキー"})),await a(e.getByLabelText("APIキー")).toBeVisible()}};t.parameters={...t.parameters,docs:{...t.parameters?.docs,source:{originalSource:"{}",...t.parameters?.docs?.source},description:{story:"1つめの手順。",...t.parameters?.docs?.description}}};r.parameters={...r.parameters,docs:{...r.parameters?.docs,source:{originalSource:`{
  play: async () => {
    await userEvent.click(await screen.findByRole('button', {
      name: 'ブラウザでログイン'
    }));
    await expect(screen.getByText(/QURI-1234 であることを確かめて/)).toBeVisible();
  }
}`,...r.parameters?.docs?.source},description:{story:"ブラウザでの承認を待っているとき。ブラウザに出たコードと見比べられます。",...r.parameters?.docs?.description}}};i.parameters={...i.parameters,docs:{...i.parameters?.docs,source:{originalSource:`{
  args: {
    bridge: createDesktopBridge(SETUP_STATUS.signedIn)
  }
}`,...i.parameters?.docs?.source},description:{story:"2つめの手順。選んだ方法の操作だけを見せます。",...i.parameters?.docs?.description}}};o.parameters={...o.parameters,docs:{...o.parameters?.docs,source:{originalSource:`{
  args: {
    bridge: createDesktopBridge(SETUP_STATUS.signedIn)
  },
  play: async () => {
    await userEvent.click(await screen.findByRole('button', {
      name: 'ブラウザでサインイン'
    }));
    await expect(screen.getByRole('button', {
      name: 'URLをコピー'
    })).toBeVisible();
    await expect(document.documentElement.scrollWidth).toBeLessThanOrEqual(window.innerWidth);
  }
}`,...o.parameters?.docs?.source},description:{story:"2つめの手順で、ブラウザでのサインインを待っているとき。",...o.parameters?.docs?.description}}};n.parameters={...n.parameters,docs:{...n.parameters?.docs,source:{originalSource:`{
  args: {
    bridge: createDesktopBridge(SETUP_STATUS.signedIn)
  },
  play: async () => {
    await userEvent.click(await screen.findByRole('radio', {
      name: 'OpenAIのAPIキー'
    }));
    await expect(screen.getByLabelText('APIキー')).toBeVisible();
  }
}`,...n.parameters?.docs?.source},description:{story:"2つめの手順で、APIキーを選んだとき。",...n.parameters?.docs?.description}}};const j=["SignInToQuri","WaitingForQuriSignIn","ConnectToAi","WaitingForChatGptSignIn","ConnectWithApiKey"];export{i as ConnectToAi,n as ConnectWithApiKey,t as SignInToQuri,o as WaitingForChatGptSignIn,r as WaitingForQuriSignIn,j as __namedExportsOrder,Y as default};
