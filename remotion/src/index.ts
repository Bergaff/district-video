import {registerRoot} from 'remotion';
import {loadFonts} from './lib/fonts';
import {Root} from './Root';

// Стартуем загрузку шрифтов максимально рано; компоненты ждут readiness через delayRender.
void loadFonts();

registerRoot(Root);
