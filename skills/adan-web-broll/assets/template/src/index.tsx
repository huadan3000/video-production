import React from 'react';
import {Composition,registerRoot} from 'remotion';
import {PageFocus,TOTAL} from './Focus';
import c from './scene.json';
const Root=()=> <Composition id="WebBroll" component={PageFocus} durationInFrames={TOTAL} fps={c.fps} width={c.width} height={c.height}/>;
registerRoot(Root);
