import Svg, { Circle, Path, Rect } from "react-native-svg";

type P = { size?: number; color?: string };
const S = ({ size = 22, color = "#fff", children }: P & { children: React.ReactNode }) => (
  <Svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth={2.2} strokeLinecap="round" strokeLinejoin="round">
    {children}
  </Svg>
);

export const MenuIcon = (p: P) => <S {...p}><Path d="M4 7h16M4 12h16M4 17h16" /></S>;
export const InfoIcon = (p: P) => (
  <S {...p}><Circle cx={12} cy={12} r={9.5} /><Path d="M12 11v6" /><Circle cx={12} cy={7.6} r={1.2} fill={p.color} stroke="none" /></S>
);
export const QrIcon = (p: P) => (
  <S {...p}><Rect x={3} y={3} width={7} height={7} rx={1} /><Rect x={14} y={3} width={7} height={7} rx={1} /><Rect x={3} y={14} width={7} height={7} rx={1} /><Path d="M14 14h3v3M21 14v7h-7" /></S>
);
export const PlayIcon = ({ size = 22, color = "#fff" }: P) => (
  <Svg width={size} height={size} viewBox="0 0 24 24"><Path d="M7 4.5v15l13-7.5z" fill={color} /></Svg>
);
export const PauseIcon = ({ size = 22, color = "#fff" }: P) => (
  <Svg width={size} height={size} viewBox="0 0 24 24"><Rect x={6} y={5} width={4} height={14} rx={1} fill={color} /><Rect x={14} y={5} width={4} height={14} rx={1} fill={color} /></Svg>
);
export const LoopIcon = (p: P) => <S {...p}><Path d="M4 11V9a3 3 0 013-3h12l-3-3M20 13v2a3 3 0 01-3 3H5l3 3" /></S>;
export const ChevronDown = (p: P) => <S {...p}><Path d="M6 9l6 6 6-6" /></S>;
export const ChevronUp = (p: P) => <S {...p}><Path d="M6 15l6-6 6 6" /></S>;
export const HomeIcon = (p: P) => <S {...p}><Path d="M4 11l8-7 8 7v9h-5v-6H9v6H4z" /></S>;
export const AboutIcon = (p: P) => (
  <S {...p}><Circle cx={12} cy={12} r={9.5} /><Path d="M9.5 9.5a2.5 2.5 0 114 2c-1 .6-1.5 1.2-1.5 2.5M12 17v.5" /></S>
);
export const GearIcon = (p: P) => (
  <S {...p}><Circle cx={12} cy={12} r={3.2} /><Path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1" /></S>
);
export const TorchIcon = (p: P) => <S {...p}><Path d="M8 3h8l-2 6v12h-4V9z" /></S>;
export const CloseIcon = (p: P) => <S {...p}><Path d="M6 6l12 12M18 6L6 18" /></S>;

// The Kvitter bird: one small songbird, used as logo and on the cards.
export const BirdMark = ({ size = 64, color = "#f4efd0", eye = "#121735" }: P & { eye?: string }) => (
  <Svg width={size} height={size} viewBox="0 0 100 100">
    <Path fill={color} d="M18 66c8-2 15-6 20-12-6-9-6-22 2-31 9-10 25-11 34-1 3 3 5 7 6 11l12 4-12 4c-1 17-13 31-30 34-10 2-20 0-28-5z" />
    <Path fill={eye} opacity={0.28} d="M40 56c10 1 22-4 26-14-8 5-18 7-26 6z" />
    <Circle cx={66} cy={33} r={3.6} fill={eye} />
    <Path d="M44 82l-4 10M54 82l2 10" stroke={color} strokeWidth={3} strokeLinecap="round" />
  </Svg>
);
