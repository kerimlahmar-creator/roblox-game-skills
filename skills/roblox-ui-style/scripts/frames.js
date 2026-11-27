// Extract frames from a screen recording, so UI motion can be MEASURED.
//
//   osascript -l JavaScript frames.js <video.mov> <outdir> [fps=60] [start=0] [end=duration] [maxWidth=1400]
//
// Writes outdir/f_00000.png ... and outdir/frames.json ([{"i":0,"t":0.0,"file":...}]).
// JavaScript for Automation + AVFoundation: ships with macOS and needs no compiler.
// (A Swift version broke the day the Command Line Tools SDK and swiftc drifted apart,
// and ffmpeg is usually not installed.)
ObjC.import('AVFoundation');
ObjC.import('AppKit');
ObjC.import('CoreMedia');
// The bridge does not expose AVFoundation classes as $.AVURLAsset; look them up by name.
const AVURLAsset = $.NSClassFromString('AVURLAsset');
const AVAssetImageGenerator = $.NSClassFromString('AVAssetImageGenerator');

function run(argv) {
  if (argv.length < 2) return 'usage: frames.js <video> <outdir> [fps] [start] [end] [maxWidth]';
  const url = $.NSURL.fileURLWithPath(argv[0]);
  const out = argv[1];
  const fps = argv.length > 2 ? parseFloat(argv[2]) : 60;
  const asset = AVURLAsset.URLAssetWithURLOptions(url, $());
  const dur = $.CMTimeGetSeconds(asset.duration);
  const start = argv.length > 3 ? parseFloat(argv[3]) : 0;
  const end = argv.length > 4 ? Math.min(parseFloat(argv[4]), dur) : dur;
  const maxW = argv.length > 5 ? parseFloat(argv[5]) : 1400;

  $.NSFileManager.defaultManager.createDirectoryAtPathWithIntermediateDirectoriesAttributesError(out, true, $(), $());
  const gen = AVAssetImageGenerator.assetImageGeneratorWithAsset(asset);
  gen.requestedTimeToleranceBefore = $.kCMTimeZero;
  gen.requestedTimeToleranceAfter = $.kCMTimeZero;
  gen.maximumSize = $.NSMakeSize(maxW, maxW * 2);

  const index = [];
  for (let i = 0; ; i++) {
    const t = start + i / fps;
    if (t > end) break;
    const cg = gen.copyCGImageAtTimeActualTimeError($.CMTimeMakeWithSeconds(t, 600), null, null);
    if (!cg || cg.isNil && cg.isNil()) continue;
    const rep = $.NSBitmapImageRep.alloc.initWithCGImage(cg);
    const data = rep.representationUsingTypeProperties($.NSBitmapImageFileTypePNG, $());
    const name = 'f_' + String(i).padStart(5, '0') + '.png';
    data.writeToFileAtomically(out + '/' + name, true);
    index.push({ i: i, t: Math.round(t * 1000) / 1000, file: name });
  }
  const json = $.NSString.alloc.initWithUTF8String(JSON.stringify(index, null, 1));
  json.writeToFileAtomicallyEncodingError(out + '/frames.json', true, $.NSUTF8StringEncoding, $());
  return index.length + ' frames, ' + dur.toFixed(2) + 's video -> ' + out;
}
