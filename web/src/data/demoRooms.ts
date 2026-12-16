import type { TeamChatTransport } from "../lib/teamChatRoom.ts";
import type { AssignedWorkout } from "../lib/types.ts";
import type { ChatMessageWire, ChatCardWire, PlanCardPayload, PlanDayWire, BodyReportPayload } from "./apiClient.ts";
import { shiftLocalDate } from "../lib/trainingLoad.ts";
import { randomUUID } from "../lib/secureContext.ts";
import { demoAnswer, type DemoCoachFacts } from "./coachChatTransport.demo.ts";
import { DEMO_TEAM_ID } from "./demoData.ts";

type Role = "coach" | "athlete";

// One instance per signed-in demo workspace. Messages never leave the tab.
export function demoRooms(athlete: {id:string; name:string}, today:string, update:(rows:AssignedWorkout[],remove?:string)=>void, facts:()=>DemoCoachFacts, report:(p:BodyReportPayload)=>Promise<unknown>) {
  const messages: ChatMessageWire[] = [];
  const cards: ChatCardWire[] = [];
  const read:Record<Role,number> = {coach:0,athlete:0};
  const plans = new Map<string,AssignedWorkout[]>();
  const title = (role:Role)=>role==="coach"?"周教練":athlete.name;
  const transport = (role:Role):TeamChatTransport=>{
    const coach=role==="coach";
    const peer=coach?"athlete":"coach";
    const ownKind=coach?"plan":"body_report";
    function add(body:string, sender:ChatMessageWire["sender_kind"]="user",payload:ChatMessageWire["payload"]={}) {
      const mentions=sender==="user" && /^@AI/.test(body);
      const m:ChatMessageWire={id:randomUUID(),sender_kind:sender,sender_id:sender==="user"?role:null,
        sender_name:sender==="user"?title(role):"RunSense",sender_is_coach:coach&&sender==="user",mine:false,
        body:body.replace(/^@AI/,"@助手"),retracted:false,mentions_ai:mentions,ai_state:mentions?"done":null,payload,created_at:new Date().toISOString()};
      messages.push(m);
      return m;
    }
    function pending(id:string){
      const card=cards.find(c=>c.id===id && c.kind===ownKind && c.status==="pending");
      if(!card)throw Error("找不到可確認的卡片");
      return card;
    }
    function records(card:ChatCardWire) {
      const p=card.payload as PlanCardPayload;
      return p.plan.days.filter(d=>!d.removed && d.date && p.athletes[0].selected).flatMap(d=>d.items.map((it,i)=>{
        const blocks=it.variants?.all??[];
        const seconds=blocks.reduce((sum,b)=>sum+b.reps*(b.duration_s??0),0);
        return {id:card.id+"-"+i,teamId:DEMO_TEAM_ID,athleteId:athlete.id,localDate:d.date!,title:it.title,
          durationMinutes:Math.ceil(seconds/60),intensityLabel:"教練指定",status:"SCHEDULED" as const};
      }));
    }
    function preview(card:ChatCardWire) {
      const p=card.payload as PlanCardPayload;
      card.preview={rows:p.plan.days.map(d=>({key:d.key,date:d.date,entries:p.athletes[0].selected?[{
        athlete_id:athlete.id,name:athlete.name,status:"new",items:records(card).map(row=>({
          title:row.title,missing_variant:false,summary:null,record:{title:row.title,duration_minutes:row.durationMinutes,
          intensity_label:row.intensityLabel,structure:[],tracked:true,notes:null}
        }))
      }]:[]}))};
    }
    const unavailable=async()=>{throw Error("此功能需要連線版")};
    return {
      async listRooms(){
        return {rooms:[{id:"demo-direct",team_id:DEMO_TEAM_ID,kind:"direct",title:title(peer),athlete_id:athlete.id,
          my_role:role,unread:messages.slice(read[role]).filter(m=>m.sender_id===peer).length,
          last_message:messages.at(-1)?.body??null,last_at:messages.at(-1)?.created_at??null}]};
      },
      async listMessages(){return {messages:messages.map(m=>({...m,mine:m.sender_id===role})),cards:structuredClone(cards.filter(c=>c.kind===ownKind)),
        is_coach:coach,last_read_at:messages[read[role]-1]?.created_at??null}},
      async markRead(){read[role]=messages.length},
      async send(_,body){
        if(!coach && /^@AI/.test(body) && !/身體回報|記錄不適/.test(body)
            && /負荷|睡|HRV|FIT|步頻|心率|氣溫|天氣|下雨|指引|能跑|可以跑|課表|隊友/i.test(body)){
          const reply=demoAnswer(body.replace(/^@AI/,""),facts(),false);
          return {private_answer:reply.text,citations:reply.steps.flatMap(event=>event.kind==="step"&&event.step.step==="REVIEWED_GUIDANCE"?event.step.citations??[]:[])};
        }
        const source=add(body);
        if(!source.mentions_ai)return;
        const text=body.replace(/^@AI\s*/,"");
        const danger=/胸痛|胸口痛|呼吸困難|無法負重|劇痛|昏倒/.test(text);
        if(danger){add("停止跑步並尋求醫療協助。離線示範不提供診斷。","ai");return}
        let payload:PlanCardPayload|BodyReportPayload;
        if(coach){
          const min=Number(text.normalize("NFKC").match(/(\d+)\s*(?:分鐘|分|min)/i)?.[1]);
          if(!min||min>600||/週|星期|間歇|組|公里|km|配速|後日/i.test(text)||/痛|不適|受傷|不舒服|只有|最多/.test(text)){
            add("請先確認選手的感受與可用時間。示範可輸入「@助手 明天輕鬆跑 30 分鐘」。","ai");return;
          }
          const date=text.match(/\d{4}-\d\d-\d\d/)?.[0]??shiftLocalDate(today,/後天/.test(text)?2:/明天|明日/.test(text)?1:0);
          const label=text.match(/恢復跑|節奏跑|慢跑|輕鬆跑|長跑|有氧跑/)?.[0]??"跑步";
          payload={today,athletes:[{id:athlete.id,name:athlete.name,sex:null,selected:true}],source_text:text,plan:{days:[{
            date,date_hint:"",key:"one",source:text,removed:false,problems:[],
            items:[{type:"run",title:label,variants:{all:[{duration_s:min*60,distance_m:null,reps:1,target_s_per_km:null,
              target_mode:"exact",target_text:null,rest_s:null,rest_after_s:null}]}}]
          }]}};
        }else{
          if(!/痛|痠|不適|回報|不舒服|疲勞|緊繃/.test(text)){
            add("離線助手可整理身體回報，例如「@助手 今天膝蓋有點痠」。課表由教練確認。","ai");return
          }
          payload={body_part:text.match(/膝蓋|小腿|腳踝|大腿|足底/)?.[0]??null,description:text,quote:text,pain_score:null,
            severity_band:null,red_flags:{},triage:{urgency:"SELF_CARE_NEXT_STEP",next_step:"",flags:[],running_allowed:false}};
        }
        const card:ChatCardWire={id:randomUUID(),kind:ownKind,status:"pending",payload,created_at:source.created_at,source_message_id:source.id};
        if(coach)preview(card);
        cards.push(card);
      },
      async editCard(id,edit){
        const card=pending(id);
        if(coach){
          const p=card.payload as PlanCardPayload;
          if(Array.isArray(edit.days))p.plan.days=edit.days as PlanDayWire[];
          if(Array.isArray(edit.athletes))p.athletes[0].selected=!!edit.athletes[0]?.selected;
          preview(card);
        }else{
          const report=card.payload as BodyReportPayload;
          Object.assign(report,edit);
          if(Object.values(report.red_flags).some(Boolean)||report.severity_band==="SEVERE")
            report.triage={urgency:"PROMPT_CLINICIAN",next_step:"暫停跑步，請尋求醫療評估。",flags:[],running_allowed:false};
        }
      },
      async confirmPlanCard(id){
        const c=pending(id);
        if(!coach)throw Error("僅限教練");
        const rows=records(c);
        if(!rows.length||rows.some(r=>!r.durationMinutes||r.durationMinutes>600||r.localDate<today))throw Error("請選擇選手、今天或之後的日期和有效的分鐘數");
        update(rows);plans.set(id,rows);c.status="confirmed";
        add("已排入 "+rows.map(r=>r.localDate+" "+r.title+" "+r.durationMinutes+" 分鐘").join("、"),"system",{batch_id:id});
      },
      async confirmReportCard(id){
        const c=pending(id);
        if(coach)throw Error("僅限選手");
        const submitted=c.payload as BodyReportPayload;
        if(!submitted.severity_band)throw Error("請選擇程度");
        await report(submitted);
        c.status="confirmed";
      },
      async dismissCard(id){pending(id).status="dismissed"},
      async retractMessage(id){
        const m=messages.find(m=>m.id===id&&m.sender_id===role);
        if(!m)return;
        m.body="訊息已收回";m.retracted=true;
        for(const c of cards)if(c.source_message_id===id&&c.status==="pending")c.status="cancelled";
      },
      async revokeBatch(id){
        if(!coach||!plans.has(id))return;
        plans.delete(id);update([],id);
        const m=messages.find(m=>m.payload.batch_id===id);
        if(m){m.payload.revoked=true;m.body="課表已撤銷"}
      },
      draftWeek:unavailable,scheduleSuggestion:unavailable,declineSuggestion:unavailable,recordDraftReview:unavailable,
      confirmScheduleDraft:unavailable,describeError:e=>e instanceof Error?e.message:null
    }
  };
  return {coach:transport("coach"),athlete:transport("athlete")};
}
