import{j as e,r as f,P as h}from"./iframe-B5k_kRX0.js";import{I as u}from"./ImmersiveLayout-BrBTZcgH.js";import{C as y,a as j,H as v,P as b,b as N,c as w}from"./chat-DjNZuSt4.js";import{C as x}from"./chat-message-Cx7JyIyN.js";import{P,a as S,b as C,c as M}from"./prompt-input-DkaKPw_4.js";import{C as E}from"./chevron-left-4YjdVyrC.js";import{C as R}from"./chevron-right-CHGmw4G4.js";import{D as L}from"./download-DNNnkdqe.js";import{P as A}from"./plus-CGd09MG-.js";import{A as T}from"./arrow-up-DoeUl55U.js";import"./preload-helper-PPVm8Dsz.js";import"./messages-cHuXUTxp.js";import"./overlay-panel-C9Mh8NpU.js";import"./index-CD2ADp01.js";import"./index-g7ow8zBB.js";import"./index-bko5afPu.js";import"./index-CkMhdNKT.js";import"./index-Dx2L2NQS.js";import"./index-RoMY1wVh.js";import"./index-BH5PnuSC.js";import"./index-1eNne0BO.js";import"./utils-DFkqoX9a.js";import"./bundle-mjs-Bbg69IUi.js";import"./useMediaQuery-DpTlbcDc.js";import"./utils-XXeCU7TR.js";import"./createLucideIcon-DTxsXLIK.js";import"./loader-circle-B6FE89bv.js";import"./x-Dh8gV8ej.js";import"./button-xroafd7l.js";import"./index-BP1BFjtu.js";import"./popover-DN5oBe-R.js";import"./index-Flx-VCg8.js";import"./index-B7FqrnAz.js";import"./search-Beg7A55p.js";import"./file-text-D9K6TVCg.js";import"./check-C8VUBAk6.js";const{expect:p,userEvent:g,within:O}=__STORYBOOK_MODULE_TEST__,he={title:"Components/layout/ImmersiveLayout",component:u,tags:["autodocs"],parameters:{layout:"fullscreen"}};function B({onClose:r}){return e.jsxs(y,{children:[e.jsxs(j,{children:[e.jsxs("span",{className:"inline-flex items-center rounded-full border border-border glass px-1",children:[e.jsx("button",{className:"p-2 text-secondary-foreground hover:text-foreground transition-colors",children:e.jsx(v,{className:"size-4"})}),e.jsx("button",{className:"p-2 text-secondary-foreground hover:text-foreground transition-colors",children:e.jsx(A,{className:"size-4"})})]}),r&&e.jsx("button",{onClick:r,className:"inline-flex rounded-full border border-border glass p-2 text-secondary-foreground hover:text-foreground transition-colors","aria-label":"チャットを閉じる",children:e.jsx(b,{className:"size-4"})})]}),e.jsx(N,{children:e.jsxs("div",{className:"space-y-4",children:[e.jsx(x,{role:"user",children:"この教材の Attention 機構について質問があります"}),e.jsx(x,{role:"assistant",children:"はい、Attention機構についてお答えします。Attentionは入力シーケンスの各要素間の関連度を計算し、重要な情報に焦点を当てる仕組みです。何について詳しく知りたいですか？"})]})}),e.jsx(w,{children:e.jsxs(P,{onSubmit:t=>t.preventDefault(),children:[e.jsx(S,{placeholder:"質問を入力…"}),e.jsx(C,{children:e.jsx(M,{children:e.jsx(T,{className:"size-4"})})})]})})]})}function m({direction:r="ltr",initiallyOpen:t=!0}){const[o,s]=f.useState(t);return e.jsx(h,{dir:r,children:e.jsx("div",{dir:r,className:"contents",children:e.jsx(u,{onClose:()=>{},headerActions:e.jsxs(e.Fragment,{children:[e.jsx("button",{className:"p-2 text-secondary-foreground hover:text-foreground transition-colors",children:e.jsx(E,{className:"size-4 rtl:-scale-x-100"})}),e.jsx("span",{className:"text-xs text-secondary-foreground",children:e.jsx("bdi",{dir:"ltr",children:"3 / 12"})}),e.jsx("button",{className:"p-2 text-secondary-foreground hover:text-foreground transition-colors",children:e.jsx(R,{className:"size-4 rtl:-scale-x-100"})}),e.jsx("button",{className:"p-2 text-secondary-foreground hover:text-foreground transition-colors",children:e.jsx(L,{className:"size-4"})})]}),sidePanel:e.jsx(B,{onClose:()=>s(!1)}),sidePanelOpen:o,onToggleSidePanel:()=>s(!o),children:e.jsx("div",{className:"flex h-full items-center justify-center text-muted-foreground",children:"PDF ビューア領域"})})})})}const l={render:()=>e.jsx(m,{})},a={render:()=>e.jsx(m,{direction:"rtl"})},n={globals:{viewport:{value:"iphoneSE"}},render:()=>e.jsx(m,{direction:"rtl",initiallyOpen:!1}),play:async({canvas:r,canvasElement:t})=>{const o=r.getByRole("button",{name:"パネルを開く"});await g.click(o);const s=O(t.ownerDocument.body);await p(s.getByRole("dialog")).toHaveAttribute("dir","rtl"),await g.keyboard("{Escape}"),await p(s.queryByRole("dialog")).toBeNull(),await p(o).toHaveFocus()}},i={globals:{viewport:{value:"iphoneSE"}},render:()=>e.jsx(m,{})},c={args:{onClose:()=>{},children:null},render:r=>e.jsx(u,{...r,children:e.jsxs("div",{className:"mx-auto flex h-full max-w-2xl flex-col justify-center gap-8 px-8",children:[e.jsx("div",{className:"text-lg font-medium text-foreground",children:"問題 2 / 5"}),e.jsx("div",{className:"text-foreground",children:"Attention機構において、Query・Key・Value の3つの行列が果たす役割をそれぞれ簡潔に説明してください。"}),e.jsx("textarea",{className:"min-h-[120px] rounded-lg border border-input bg-background px-4 py-3 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring",placeholder:"回答を入力..."}),e.jsx("div",{className:"flex justify-end",children:e.jsx("button",{className:"rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:opacity-90 transition-opacity",children:"回答する"})})]})})},d={args:{onClose:()=>{},children:e.jsx("div",{className:"flex h-full items-center justify-center text-muted-foreground",children:"コンテンツ領域"})}};l.parameters={...l.parameters,docs:{...l.parameters?.docs,source:{originalSource:`{
  render: () => <MaterialViewerStory />
}`,...l.parameters?.docs?.source}}};a.parameters={...a.parameters,docs:{...a.parameters?.docs,source:{originalSource:`{
  render: () => <MaterialViewerStory direction="rtl" />
}`,...a.parameters?.docs?.source},description:{story:"RTL ではメイン教材の右側を開始側にし、チャットを左の終了側に置く。",...a.parameters?.docs?.description}}};n.parameters={...n.parameters,docs:{...n.parameters?.docs,source:{originalSource:`{
  globals: {
    viewport: {
      value: 'iphoneSE'
    }
  },
  render: () => <MaterialViewerStory direction="rtl" initiallyOpen={false} />,
  play: async ({
    canvas,
    canvasElement
  }) => {
    const trigger = canvas.getByRole('button', {
      name: 'パネルを開く'
    });
    await userEvent.click(trigger);
    const portal = within(canvasElement.ownerDocument.body);
    await expect(portal.getByRole('dialog')).toHaveAttribute('dir', 'rtl');
    await userEvent.keyboard('{Escape}');
    await expect(portal.queryByRole('dialog')).toBeNull();
    await expect(trigger).toHaveFocus();
  }
}`,...n.parameters?.docs?.source},description:{story:"モバイル幅のRTLで補助パネルの配置と、閉じた後のトリガーへのフォーカス復帰を確認する。",...n.parameters?.docs?.description}}};i.parameters={...i.parameters,docs:{...i.parameters?.docs,source:{originalSource:`{
  globals: {
    viewport: {
      value: 'iphoneSE'
    }
  },
  render: () => <MaterialViewerStory />
}`,...i.parameters?.docs?.source},description:{story:"<lg で右パネルが overlay 化し、操作バーがノッチに被らないことの確認用（iPhone 幅）",...i.parameters?.docs?.description}}};c.parameters={...c.parameters,docs:{...c.parameters?.docs,source:{originalSource:`{
  args: {
    onClose: () => {},
    children: null
  },
  render: args => <ImmersiveLayout {...args}>
      <div className="mx-auto flex h-full max-w-2xl flex-col justify-center gap-8 px-8">
        <div className="text-lg font-medium text-foreground">問題 2 / 5</div>
        <div className="text-foreground">
          Attention機構において、Query・Key・Value
          の3つの行列が果たす役割をそれぞれ簡潔に説明してください。
        </div>
        <textarea className="min-h-[120px] rounded-lg border border-input bg-background px-4 py-3 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring" placeholder="回答を入力..." />
        <div className="flex justify-end">
          <button className="rounded-lg bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:opacity-90 transition-opacity">
            回答する
          </button>
        </div>
      </div>
    </ImmersiveLayout>
}`,...c.parameters?.docs?.source}}};d.parameters={...d.parameters,docs:{...d.parameters?.docs,source:{originalSource:`{
  args: {
    onClose: () => {},
    children: <div className="flex h-full items-center justify-center text-muted-foreground">
        コンテンツ領域
      </div>
  }
}`,...d.parameters?.docs?.source}}};const ye=["MaterialViewer","RightToLeft","MobileRightToLeft","Mobile","ProbingSession","Minimal"];export{l as MaterialViewer,d as Minimal,i as Mobile,n as MobileRightToLeft,c as ProbingSession,a as RightToLeft,ye as __namedExportsOrder,he as default};
