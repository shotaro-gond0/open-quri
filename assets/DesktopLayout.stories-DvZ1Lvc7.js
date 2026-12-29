import{j as t,P as x,r as S}from"./iframe-B5k_kRX0.js";import{m as T}from"./mock-sidebar-data-BfMJ11dv.js";import"./index-RoMY1wVh.js";import"./api-context-Clv2JN5U.js";import{S as g}from"./SidebarContent-5nICiJQR.js";import"./themeStore-DkJEtYR7.js";import{D as m}from"./DesktopLayout-Cj4lDlZU.js";import"./preload-helper-PPVm8Dsz.js";import"./index-BH5PnuSC.js";import"./createLucideIcon-DTxsXLIK.js";import"./utils-DFkqoX9a.js";import"./bundle-mjs-Bbg69IUi.js";import"./messages-cHuXUTxp.js";import"./dropdown-menu-Di-aKS8D.js";import"./index-g7ow8zBB.js";import"./index-bko5afPu.js";import"./index-Dx2L2NQS.js";import"./index-DClJ_4bj.js";import"./index-CkMhdNKT.js";import"./index-1eNne0BO.js";import"./index-Flx-VCg8.js";import"./index-B7FqrnAz.js";import"./chevron-right-CHGmw4G4.js";import"./check-C8VUBAk6.js";import"./editable-chat-list-CIV0-6TQ.js";import"./button-xroafd7l.js";import"./index-BP1BFjtu.js";import"./dialog-Djm6Y9-k.js";import"./index-CD2ADp01.js";import"./x-Dh8gV8ej.js";import"./content-locale-C_5bzdUW.js";import"./plus-CGd09MG-.js";import"./circle-user-DMC3dJiT.js";import"./chevron-down-Cqt6bdhX.js";import"./settings-jrQaqxGe.js";import"./sun-DLyTJwnx.js";import"./log-out-BaPUNOCp.js";import"./circle-check-C3ALSBRL.js";import"./clock-BIz5lVxV.js";import"./middleware-3xuusGPK.js";import"./chevron-left-4YjdVyrC.js";const{expect:c,fn:n,within:h}=__STORYBOOK_MODULE_TEST__,st={title:"Shells/desktop/DesktopLayout",component:m,parameters:{layout:"fullscreen"},args:{sidebar:t.jsx(g,{...T}),sidebarOpen:!0,onToggleSidebar:n(),onBack:n(),onForward:n(),children:null},render:function(e){const[d,l]=S.useState(e.sidebarOpen);return t.jsx(m,{...e,sidebarOpen:d,onToggleSidebar:()=>l(u=>!u),children:t.jsx("div",{className:"p-8 text-sm text-muted-foreground",children:"本文"})})}},o={args:{title:"Attention機構の直感的な理解"}},i={args:{sidebarOpen:!1}},a={decorators:[r=>t.jsx(x,{dir:"rtl",children:t.jsx("div",{dir:"rtl",children:t.jsx(r,{})})})]},p="Transformer の Self-Attention で、Query・Key・Value の行列をどう計算し、スケーリングとソフトマックスを経て出力を得るかを、具体的な数値の例で一つずつ確かめたい",s={args:{title:p},decorators:[r=>t.jsx("div",{className:"w-[720px]",children:t.jsx(r,{})})],play:async({canvasElement:r})=>{const e=h(r).getByText(p);await c(e.scrollWidth).toBeGreaterThan(e.clientWidth),await c(e).toHaveAttribute("title",p)}};o.parameters={...o.parameters,docs:{...o.parameters?.docs,source:{originalSource:`{
  args: {
    title: 'Attention機構の直感的な理解'
  }
}`,...o.parameters?.docs?.source}}};i.parameters={...i.parameters,docs:{...i.parameters?.docs,source:{originalSource:`{
  args: {
    sidebarOpen: false
  }
}`,...i.parameters?.docs?.source}}};a.parameters={...a.parameters,docs:{...a.parameters?.docs,source:{originalSource:`{
  decorators: [Story => <DirectionProvider dir="rtl">
        <div dir="rtl">
          <Story />
        </div>
      </DirectionProvider>]
}`,...a.parameters?.docs?.source}}};s.parameters={...s.parameters,docs:{...s.parameters?.docs,source:{originalSource:`{
  args: {
    title: LONG_TITLE
  },
  decorators: [Story => <div className="w-[720px]">
        <Story />
      </div>],
  play: async ({
    canvasElement
  }) => {
    const title = within(canvasElement).getByText(LONG_TITLE);
    await expect(title.scrollWidth).toBeGreaterThan(title.clientWidth);
    await expect(title).toHaveAttribute('title', LONG_TITLE);
  }
}`,...s.parameters?.docs?.source}}};const nt=["SidebarOpen","SidebarClosed","RightToLeft","LongTitle"];export{s as LongTitle,a as RightToLeft,i as SidebarClosed,o as SidebarOpen,nt as __namedExportsOrder,st as default};
