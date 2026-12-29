import{j as e,r as b}from"./iframe-B5k_kRX0.js";import{u as P}from"./messages-cHuXUTxp.js";import{I as E,a as O}from"./InstructorQuestionPopover-Yvg0nozD.js";import"./preload-helper-PPVm8Dsz.js";import"./button-xroafd7l.js";import"./index-bko5afPu.js";import"./index-BP1BFjtu.js";import"./bundle-mjs-Bbg69IUi.js";import"./utils-DFkqoX9a.js";import"./label-7XmTeNcq.js";import"./index-DtFcFOgf.js";import"./index-Dx2L2NQS.js";import"./index-RoMY1wVh.js";import"./index-BH5PnuSC.js";import"./popover-DN5oBe-R.js";import"./index-g7ow8zBB.js";import"./index-CkMhdNKT.js";import"./index-1eNne0BO.js";import"./index-Flx-VCg8.js";import"./index-B7FqrnAz.js";import"./textarea-VPXmVpSk.js";import"./tooltip-rVUMJc30.js";import"./content-locale-C_5bzdUW.js";import"./createLucideIcon-DTxsXLIK.js";import"./x-Dh8gV8ej.js";import"./circle-check-C3ALSBRL.js";import"./info-HQKhlwGL.js";import"./loader-circle-B6FE89bv.js";const t="誤差逆伝播の連鎖律の部分がまだ腑に落ちません。具体例で順を追って説明してもらえますか？",o="機械学習入門 / 第3回 ニューラルネットワーク基礎",rr={title:"Components/chat/InstructorQuestionPopover",component:E,tags:["autodocs"],parameters:{layout:"centered",docs:{description:{component:"「講師にも質問する」ボタンと送信フォーム。送信・エラー処理は ChatPage が担う。"}}}};function n({defaultOpen:r=!1,...s}){const[S,l]=b.useState(r);return e.jsx("div",{className:"p-10",children:e.jsx(E,{...s,open:S,onOpenChange:l})})}function I(r){const[s,S]=b.useState(!1),[l,h]=b.useState(!0),f=A=>{S(A),A&&h(!1)};return e.jsxs("div",{className:"flex flex-col items-start gap-2 p-10",children:[e.jsx(E,{...r,open:s,onOpenChange:f,highlighted:l}),l&&e.jsx(O,{onDismiss:()=>h(!1)})]})}const a={render:r=>e.jsx(n,{...r}),args:{canAskInstructor:!0,scopeLabel:o,initialQuestion:t,onSubmit:()=>{}}},g={render:r=>e.jsx(I,{...r}),args:{canAskInstructor:!0,scopeLabel:o,initialQuestion:t,highlighted:!0,onSubmit:()=>{}},parameters:{docs:{description:{story:"初回案内の表示中は✋をアクセント色にし、案内カードとの関係を示す。"}}}},i={render:r=>e.jsx(n,{...r,defaultOpen:!0}),args:{canAskInstructor:!0,scopeLabel:o,initialQuestion:t,onSubmit:()=>{}}},c={render:r=>e.jsx(L,{...r}),args:{canAskInstructor:!1,initialQuestion:t,onSubmit:()=>{}}};function L(r){const s=P();return e.jsx(n,{...r,disabledReason:s("chat_ask_instructor_scope_required")})}const u={render:r=>e.jsx(Q,{...r}),args:{canAskInstructor:!1,initialQuestion:t,onSubmit:()=>{}}};function Q(r){const s=P();return e.jsx(n,{...r,disabledReason:s("chat_ask_instructor_pending_reason")})}const p={render:r=>e.jsx(n,{...r,defaultOpen:!0}),args:{canAskInstructor:!0,scopeLabel:o,initialQuestion:t,isSubmitting:!0,onSubmit:()=>{}}},d={render:r=>e.jsx(n,{...r,defaultOpen:!0}),args:{canAskInstructor:!0,scopeLabel:o,initialQuestion:"",validationError:"質問文を入力してください。",onSubmit:()=>{}}},m={render:r=>e.jsx(n,{...r,defaultOpen:!0}),args:{canAskInstructor:!0,scopeLabel:o,initialQuestion:t,submitted:!0,onSubmit:()=>{}}};a.parameters={...a.parameters,docs:{...a.parameters?.docs,source:{originalSource:`{
  render: args => <Harness {...args} />,
  args: {
    canAskInstructor: true,
    scopeLabel: SAMPLE_SCOPE,
    initialQuestion: SAMPLE_QUESTION,
    onSubmit: () => {}
  }
}`,...a.parameters?.docs?.source},description:{story:"送信可能・閉じた状態 (アクション行に出る入口)。クリックで Popover が開く。",...a.parameters?.docs?.description}}};g.parameters={...g.parameters,docs:{...g.parameters?.docs,source:{originalSource:`{
  // カードを外すと ✋ の aria-describedby が参照先を失う。
  render: args => <HighlightedHarness {...args} />,
  args: {
    canAskInstructor: true,
    scopeLabel: SAMPLE_SCOPE,
    initialQuestion: SAMPLE_QUESTION,
    highlighted: true,
    onSubmit: () => {}
  },
  parameters: {
    docs: {
      description: {
        story: '初回案内の表示中は✋をアクセント色にし、案内カードとの関係を示す。'
      }
    }
  }
}`,...g.parameters?.docs?.source}}};i.parameters={...i.parameters,docs:{...i.parameters?.docs,source:{originalSource:`{
  render: args => <Harness {...args} defaultOpen />,
  args: {
    canAskInstructor: true,
    scopeLabel: SAMPLE_SCOPE,
    initialQuestion: SAMPLE_QUESTION,
    onSubmit: () => {}
  }
}`,...i.parameters?.docs?.source},description:{story:"Popover を開いた状態 (送信フォーム)。",...i.parameters?.docs?.description}}};c.parameters={...c.parameters,docs:{...c.parameters?.docs,source:{originalSource:`{
  render: args => <DisabledScopeMissingHarness {...args} />,
  args: {
    canAskInstructor: false,
    initialQuestion: SAMPLE_QUESTION,
    onSubmit: () => {}
  }
}`,...c.parameters?.docs?.source},description:{story:"スコープ未設定: 押せず、tooltip で理由を表示する (hover/focus で表示)。",...c.parameters?.docs?.description}}};u.parameters={...u.parameters,docs:{...u.parameters?.docs,source:{originalSource:`{
  render: args => <DisabledPendingHarness {...args} />,
  args: {
    canAskInstructor: false,
    initialQuestion: SAMPLE_QUESTION,
    onSubmit: () => {}
  }
}`,...u.parameters?.docs?.source},description:{story:"オープンな質問あり (1スレッド1オープン): 押せず、回答待ちの旨を tooltip で表示する。",...u.parameters?.docs?.description}}};p.parameters={...p.parameters,docs:{...p.parameters?.docs,source:{originalSource:`{
  render: args => <Harness {...args} defaultOpen />,
  args: {
    canAskInstructor: true,
    scopeLabel: SAMPLE_SCOPE,
    initialQuestion: SAMPLE_QUESTION,
    isSubmitting: true,
    onSubmit: () => {}
  }
}`,...p.parameters?.docs?.source},description:{story:"送信中: 入力・送信を無効化し、閉じさせない。",...p.parameters?.docs?.description}}};d.parameters={...d.parameters,docs:{...d.parameters?.docs,source:{originalSource:`{
  render: args => <Harness {...args} defaultOpen />,
  args: {
    canAskInstructor: true,
    scopeLabel: SAMPLE_SCOPE,
    initialQuestion: '',
    validationError: '質問文を入力してください。',
    onSubmit: () => {}
  }
}`,...d.parameters?.docs?.source},description:{story:"バリデーションエラー (422): フィールド近傍に inline 表示する。",...d.parameters?.docs?.description}}};m.parameters={...m.parameters,docs:{...m.parameters?.docs,source:{originalSource:`{
  render: args => <Harness {...args} defaultOpen />,
  args: {
    canAskInstructor: true,
    scopeLabel: SAMPLE_SCOPE,
    initialQuestion: SAMPLE_QUESTION,
    submitted: true,
    onSubmit: () => {}
  }
}`,...m.parameters?.docs?.source},description:{story:"送信成功(201)後の確認ビュー: ベストエフォート対応 (返信は保証しない) である旨を伝える。",...m.parameters?.docs?.description}}};const er=["Default","Highlighted","Open","DisabledScopeMissing","DisabledPending","Submitting","ValidationError","Sent"];export{a as Default,u as DisabledPending,c as DisabledScopeMissing,g as Highlighted,i as Open,m as Sent,p as Submitting,d as ValidationError,er as __namedExportsOrder,rr as default};
