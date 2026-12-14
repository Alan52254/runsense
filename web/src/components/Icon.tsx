/* One coherent icon language for RunSense.
 * Phosphor supplies purpose-built running, training, health, and coaching
 * symbols instead of generic sparkle/plus/gauge shorthand. */

import {
  ArrowsClockwise,
  At,
  CalendarBlank,
  CaretDown,
  CaretLeft,
  CaretRight,
  CaretUp,
  ChartLineUp,
  Chats,
  ChatCircleText,
  Check,
  ClipboardText,
  Cloud,
  Drop,
  DownloadSimple,
  FirstAidKit,
  Speedometer,
  GearSix,
  Heartbeat,
  House,
  Info,
  Fire,
  FlagCheckered,
  LinkSimple,
  ListChecks,
  LockKey,
  MagnifyingGlass,
  PaperPlaneRight,
  Moon,
  Mountains,
  PersonSimpleRun,
  Plus,
  Pulse,
  ShieldCheck,
  SignOut,
  SneakerMove,
  Sun,
  Thermometer,
  Timer,
  Trash,
  Translate,
  UsersThree,
  Warning,
  WifiHigh,
  WifiSlash,
  Wind,
  X,
} from "@phosphor-icons/react";
import type { Icon as PhosphorIcon, IconWeight } from "@phosphor-icons/react";

export type IconName =
  | "activity"
  | "at"
  | "alert"
  | "assignment"
  | "body-status"
  | "calendar"
  | "check"
  | "chevron-down"
  | "chevron-left"
  | "chevron-right"
  | "chevron-up"
  | "cloud"
  | "messages"
  | "coach-note"
  | "download"
  | "drop"
  | "energy"
  | "finish"
  | "gauge"
  | "heart"
  | "history"
  | "home"
  | "info"
  | "link"
  | "lock"
  | "logout"
  | "moon"
  | "mountain"
  | "plus"
  | "refresh"
  | "runner"
  | "search"
  | "send"
  | "settings"
  | "shield"
  | "shoe"
  | "stopwatch"
  | "sun"
  | "thermometer"
  | "trash"
  | "trend"
  | "translate"
  | "users"
  | "wifi"
  | "wifi-off"
  | "wind"
  | "x";

const ICONS: Record<IconName, PhosphorIcon> = {
  activity: Pulse,
  at: At,
  alert: Warning,
  assignment: ClipboardText,
  "body-status": FirstAidKit,
  calendar: CalendarBlank,
  check: Check,
  "chevron-down": CaretDown,
  "chevron-left": CaretLeft,
  "chevron-right": CaretRight,
  "chevron-up": CaretUp,
  cloud: Cloud,
  messages: Chats,
  "coach-note": ChatCircleText,
  download: DownloadSimple,
  drop: Drop,
  energy: Fire,
  finish: FlagCheckered,
  gauge: Speedometer,
  heart: Heartbeat,
  history: ListChecks,
  home: House,
  info: Info,
  link: LinkSimple,
  lock: LockKey,
  logout: SignOut,
  moon: Moon,
  mountain: Mountains,
  plus: Plus,
  refresh: ArrowsClockwise,
  runner: PersonSimpleRun,
  search: MagnifyingGlass,
  send: PaperPlaneRight,
  settings: GearSix,
  shield: ShieldCheck,
  shoe: SneakerMove,
  stopwatch: Timer,
  sun: Sun,
  thermometer: Thermometer,
  trash: Trash,
  trend: ChartLineUp,
  translate: Translate,
  users: UsersThree,
  wifi: WifiHigh,
  "wifi-off": WifiSlash,
  wind: Wind,
  x: X,
};

interface IconProps {
  name: IconName;
  size?: number;
  className?: string;
  strokeWidth?: number;
  weight?: IconWeight;
}

export function Icon({
  name,
  size = 18,
  className,
  strokeWidth = 1.6,
  weight,
}: IconProps) {
  const Glyph = ICONS[name];
  return (
    <Glyph
      className={className}
      size={size}
      weight={weight ?? (strokeWidth >= 2 ? "bold" : "regular")}
      aria-hidden="true"
      focusable="false"
    />
  );
}
