import{r as j,j as e}from"./iframe-B5k_kRX0.js";import{P as w,a as E,b as B,c as M}from"./prompt-input-DkaKPw_4.js";import{a as P,C as D}from"./chat-suggestion-D04ekzn3.js";import{c as F}from"./utils-DFkqoX9a.js";import{u as A}from"./messages-cHuXUTxp.js";import{g as R}from"./content-locale-C_5bzdUW.js";import{S as I}from"./schedule-timeline-CcnG-Zz3.js";import{A as K}from"./arrow-up-DoeUl55U.js";import{C as Y}from"./chevron-right-CHGmw4G4.js";import{A as W}from"./AppLayout-D9xBZcRh.js";import"./index-RoMY1wVh.js";import"./api-context-Clv2JN5U.js";import{S as q}from"./SidebarContent-5nICiJQR.js";import"./themeStore-DkJEtYR7.js";import{m as z}from"./mock-sidebar-data-BfMJ11dv.js";import"./preload-helper-PPVm8Dsz.js";import"./button-xroafd7l.js";import"./index-bko5afPu.js";import"./index-BP1BFjtu.js";import"./bundle-mjs-Bbg69IUi.js";import"./popover-DN5oBe-R.js";import"./index-g7ow8zBB.js";import"./index-CkMhdNKT.js";import"./index-Dx2L2NQS.js";import"./index-1eNne0BO.js";import"./index-Flx-VCg8.js";import"./index-B7FqrnAz.js";import"./createLucideIcon-DTxsXLIK.js";import"./search-Beg7A55p.js";import"./file-text-D9K6TVCg.js";import"./check-C8VUBAk6.js";import"./x-Dh8gV8ej.js";import"./date-BID15n__.js";import"./circle-_muUxSrq.js";import"./clock-BIz5lVxV.js";import"./overlay-panel-C9Mh8NpU.js";import"./index-CD2ADp01.js";import"./useMediaQuery-DpTlbcDc.js";import"./book-open-Ug7zbWyB.js";import"./index-BH5PnuSC.js";import"./dropdown-menu-Di-aKS8D.js";import"./index-DClJ_4bj.js";import"./editable-chat-list-CIV0-6TQ.js";import"./dialog-Djm6Y9-k.js";import"./plus-CGd09MG-.js";import"./circle-user-DMC3dJiT.js";import"./chevron-down-Cqt6bdhX.js";import"./settings-jrQaqxGe.js";import"./sun-DLyTJwnx.js";import"./log-out-BaPUNOCp.js";import"./circle-check-C3ALSBRL.js";import"./middleware-3xuusGPK.js";function b({courses:r,onCourseClick:o}){const c=A();return e.jsx("div",{className:"divide-y divide-border rounded-xl border border-border bg-card/80 backdrop-blur-sm",children:r.map(s=>e.jsxs("button",{onClick:()=>o?.(s.courseSlug),className:"flex w-full cursor-pointer items-center justify-between px-4 py-3 text-left transition-colors hover:bg-muted/80 first:rounded-t-xl last:rounded-b-xl",children:[e.jsx("span",{className:"text-sm font-medium text-foreground",...R(s.courseTitleLocale),children:s.courseTitle}),e.jsx("span",{className:"text-xs text-muted-foreground",children:c("home_courses_lecture_total",{count:s.totalLectures})})]},s.courseSlug))})}function H({greeting:r,placeholder:o,promptSuggestions:c=[],courseSchedules:s=[],today:v,onSubmit:S,onPromptSuggestionClick:N,onLectureClick:_,onCourseClick:f}){const[d,k]=j.useState(!1),x=s.filter(t=>!t.closed),L=s.filter(t=>t.closed),l=A(),O=o??l("home_prompt_placeholder"),p=[];for(const t of x)t.pastLecture?.scheduledAt&&p.push({slug:t.pastLecture.slug,courseSlug:t.courseSlug,title:t.pastLecture.title,courseTitle:t.courseTitle,courseTitleLocale:t.courseTitleLocale,titleLocale:t.pastLecture.titleLocale,scheduledAt:t.pastLecture.scheduledAt}),t.nextLecture?.scheduledAt&&p.push({slug:t.nextLecture.slug,courseSlug:t.courseSlug,title:t.nextLecture.title,courseTitle:t.courseTitle,courseTitleLocale:t.courseTitleLocale,titleLocale:t.nextLecture.titleLocale,scheduledAt:t.nextLecture.scheduledAt});return e.jsxs("div",{className:"relative flex h-full flex-col overflow-y-auto px-6",children:[e.jsx("div",{className:"shrink-0 basis-[12vh] lg:basis-[30vh]"}),e.jsxs("div",{className:"relative z-10 mx-auto w-full max-w-2xl space-y-8",children:[e.jsx("div",{className:"space-y-3 text-center",children:e.jsx("h1",{className:"text-2xl font-medium tracking-tight text-foreground",children:r})}),e.jsxs("div",{className:"space-y-4",children:[c.length>0&&e.jsx(P,{className:"justify-center",children:c.map(t=>e.jsx(D,{onClick:()=>N?.(t),children:t},t))}),e.jsxs(w,{onSubmit:t=>{t.preventDefault();const T=t.currentTarget.querySelector("textarea");T?.value&&S&&S(T.value)},children:[e.jsx(E,{placeholder:O}),e.jsx(B,{children:e.jsxs(M,{children:[e.jsx(K,{className:"size-4"}),e.jsx("span",{className:"sr-only",children:l("common_send")})]})})]})]}),x.length>0&&e.jsxs(e.Fragment,{children:[e.jsxs("div",{children:[e.jsx("p",{className:"mb-2 text-xs font-medium text-muted-foreground",children:l("home_courses_heading")}),e.jsx(b,{courses:x,onCourseClick:f})]}),p.length>0&&e.jsxs("div",{children:[e.jsx("p",{className:"mb-2 text-xs font-medium text-muted-foreground",children:l("home_schedule_heading")}),e.jsx(I,{entries:p,today:v,onLectureClick:_})]})]}),L.length>0&&e.jsxs("div",{children:[e.jsxs("button",{onClick:()=>k(!d),"aria-expanded":d,className:"mb-2 flex items-center gap-1 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground",children:[e.jsx(Y,{className:F("size-3 transition-transform",d&&"rotate-90")}),l("home_closed_courses_heading")]}),d&&e.jsx(b,{courses:L,onCourseClick:f})]})]}),e.jsx("div",{className:"shrink-0 basis-8"})]})}const{expect:y,userEvent:U}=__STORYBOOK_MODULE_TEST__,Ue={title:"Screens/HomeScreen",component:H,tags:["autodocs"],parameters:{layout:"fullscreen"},decorators:[r=>{const[o,c]=j.useState(!0);return e.jsx(W,{sidebarOpen:o,onToggleSidebar:()=>c(!o),sidebar:e.jsx(q,{...z}),children:e.jsx(r,{})})}]},g=new Date("2026-04-18T12:00:00+09:00"),h=["今日のおすすめ学習は？","Transformerの概要を教えて","前回の続きから"],C=[{courseSlug:"llm-2026s",courseTitle:"LLM講座 2026 Spring",totalLectures:5,pastLecture:{slug:"lecture-02",title:"第2回 Transformer アーキテクチャ",scheduledAt:"2026-04-15T10:00:00+09:00"},nextLecture:{slug:"lecture-03",title:"第3回 ファインチューニングと RLHF",scheduledAt:"2026-04-22T10:00:00+09:00"}},{courseSlug:"dl-2026s",courseTitle:"深層学習 応用講座 2026 Spring",totalLectures:2,pastLecture:{slug:"lecture-01",title:"第1回 CNN の復習",scheduledAt:"2026-04-15T13:00:00+09:00"},nextLecture:{slug:"lecture-02",title:"第2回 GAN と生成モデル",scheduledAt:"2026-04-22T13:00:00+09:00"}},{courseSlug:"ml-intro",courseTitle:"機械学習入門 2026",totalLectures:1}],n={args:{greeting:"何について学びますか？",promptSuggestions:h,courseSchedules:C,today:g}},a={args:{greeting:"何について学びますか？",promptSuggestions:h,today:g,courseSchedules:[{courseSlug:"llm-2026s",courseTitle:"LLM講座 2026 Spring",totalLectures:5,nextLecture:{slug:"lecture-01",title:"第1回 大規模言語モデルの基礎",scheduledAt:"2026-04-08T10:00:00+09:00"}}]}},i={args:{greeting:"何について学びますか？",courseSchedules:[]}},u={args:{greeting:"何について学びますか？",promptSuggestions:h,today:g,courseSchedules:[...C,{courseSlug:"nlp-2025f",courseTitle:"自然言語処理 2025 Fall",totalLectures:8,closed:!0}]},play:async({canvas:r})=>{await y(r.queryByRole("button",{name:/自然言語処理 2025 Fall/})).toBeNull(),await U.click(r.getByRole("button",{name:/提供終了したコース/})),await y(r.getByRole("button",{name:/自然言語処理 2025 Fall/})).toBeVisible()}},m={globals:{locale:"en"},args:{greeting:"What would you like to learn?",today:g,courseSchedules:[{courseSlug:"llm-2026s",courseTitle:"Quri: مقدمة في النماذج اللغوية",courseTitleLocale:"ar",totalLectures:1,nextLecture:{slug:"lecture-01",title:"https://example.com — هندسة بنية المحول",titleLocale:"ar",scheduledAt:"2026-04-22T10:00:00+09:00"}},{courseSlug:"ml-intro",courseTitle:"Intro to Machine Learning 2026",courseTitleLocale:"en",totalLectures:1}]}};n.parameters={...n.parameters,docs:{...n.parameters?.docs,source:{originalSource:`{
  args: {
    greeting: '何について学びますか？',
    promptSuggestions: mockPromptSuggestions,
    courseSchedules: mockCourseSchedules,
    today: MOCK_TODAY
  }
}`,...n.parameters?.docs?.source},description:{story:"講義スケジュールあり（複数コース）",...n.parameters?.docs?.description}}};a.parameters={...a.parameters,docs:{...a.parameters?.docs,source:{originalSource:`{
  args: {
    greeting: '何について学びますか？',
    promptSuggestions: mockPromptSuggestions,
    today: MOCK_TODAY,
    courseSchedules: [{
      courseSlug: 'llm-2026s',
      courseTitle: 'LLM講座 2026 Spring',
      totalLectures: 5,
      nextLecture: {
        slug: 'lecture-01',
        title: '第1回 大規模言語モデルの基礎',
        scheduledAt: '2026-04-08T10:00:00+09:00'
      }
    }]
  }
}`,...a.parameters?.docs?.source},description:{story:"次回講義のみ（まだ講義が開始されていないコース）",...a.parameters?.docs?.description}}};i.parameters={...i.parameters,docs:{...i.parameters?.docs,source:{originalSource:`{
  args: {
    greeting: '何について学びますか？',
    courseSchedules: []
  }
}`,...i.parameters?.docs?.source},description:{story:"コースなし（新規ユーザー等）",...i.parameters?.docs?.description}}};u.parameters={...u.parameters,docs:{...u.parameters?.docs,source:{originalSource:`{
  args: {
    greeting: '何について学びますか？',
    promptSuggestions: mockPromptSuggestions,
    today: MOCK_TODAY,
    courseSchedules: [...mockCourseSchedules, {
      courseSlug: 'nlp-2025f',
      courseTitle: '自然言語処理 2025 Fall',
      totalLectures: 8,
      closed: true
    }]
  },
  play: async ({
    canvas
  }) => {
    await expect(canvas.queryByRole('button', {
      name: /自然言語処理 2025 Fall/
    })).toBeNull();
    await userEvent.click(canvas.getByRole('button', {
      name: /提供終了したコース/
    }));
    await expect(canvas.getByRole('button', {
      name: /自然言語処理 2025 Fall/
    })).toBeVisible();
  }
}`,...u.parameters?.docs?.source},description:{story:"提供終了したコースあり。通常の一覧には出ず、折りたたみ領域から開ける（既定は閉）",...u.parameters?.docs?.description}}};m.parameters={...m.parameters,docs:{...m.parameters?.docs,source:{originalSource:`{
  globals: {
    locale: 'en'
  },
  args: {
    greeting: 'What would you like to learn?',
    today: MOCK_TODAY,
    courseSchedules: [{
      courseSlug: 'llm-2026s',
      courseTitle: 'Quri: مقدمة في النماذج اللغوية',
      courseTitleLocale: 'ar',
      totalLectures: 1,
      nextLecture: {
        slug: 'lecture-01',
        title: 'https://example.com — هندسة بنية المحول',
        titleLocale: 'ar',
        scheduledAt: '2026-04-22T10:00:00+09:00'
      }
    }, {
      courseSlug: 'ml-intro',
      courseTitle: 'Intro to Machine Learning 2026',
      courseTitleLocale: 'en',
      totalLectures: 1
    }]
  }
}`,...m.parameters?.docs?.source},description:{story:"UI が英語でも、コースと講義の本文は選択された翻訳の言語で表示される。",...m.parameters?.docs?.description}}};const Qe=["Default","NextOnly","NoCourses","WithClosedCourse","ArabicContentAndEnglishFallback"];export{m as ArabicContentAndEnglishFallback,n as Default,a as NextOnly,i as NoCourses,u as WithClosedCourse,Qe as __namedExportsOrder,Ue as default};
