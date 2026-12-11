/**
 * Конфиг Remotion: 1080×1920, 30 fps, 240 кадров задаются в Composition,
 * здесь — только настройки рендера.
 */
import {Config} from '@remotion/cli/config';

Config.setVideoImageFormat('jpeg');
Config.setOverwriteOutput(true);
Config.setConcurrency(2);
Config.setChromiumOpenGlRenderer('angle');
