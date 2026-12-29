/* Pure ES5 offline QR Code generator (Byte mode, Error Correction Level L, Versions 1-10) */
/* Compatible with Kindle Mesquite WebKit 5.12.2 - renders crisp monochrome SVG */
(function (root) {
  "use strict";

  var EXP_TABLE = [];
  var LOG_TABLE = [];
  (function initGalois() {
    var i;
    for (i = 0; i < 256; i++) {
      EXP_TABLE[i] = 0;
      LOG_TABLE[i] = 0;
    }
    var x = 1;
    for (i = 0; i < 255; i++) {
      EXP_TABLE[i] = x;
      LOG_TABLE[x] = i;
      x = x << 1;
      if (x & 256) {
        x = x ^ 285;
      }
    }
    for (i = 255; i < 512; i++) {
      EXP_TABLE[i] = EXP_TABLE[i - 255];
    }
  })();

  function gfMul(a, b) {
    if (a === 0 || b === 0) return 0;
    return EXP_TABLE[LOG_TABLE[a] + LOG_TABLE[b]];
  }

  function rsGeneratorPoly(ecLen) {
    var poly = [1];
    var i, j, next;
    for (i = 0; i < ecLen; i++) {
      next = new Array(poly.length + 1);
      for (j = 0; j < next.length; j++) next[j] = 0;
      for (j = 0; j < poly.length; j++) {
        next[j] ^= poly[j];
        next[j + 1] ^= gfMul(poly[j], EXP_TABLE[i]);
      }
      poly = next;
    }
    return poly;
  }

  function rsEncode(data, ecLen) {
    var gen = rsGeneratorPoly(ecLen);
    var msg = new Array(data.length + ecLen);
    var i, j, factor;
    for (i = 0; i < data.length; i++) msg[i] = data[i];
    for (i = data.length; i < msg.length; i++) msg[i] = 0;

    for (i = 0; i < data.length; i++) {
      factor = msg[i];
      if (factor !== 0) {
        for (j = 0; j < gen.length; j++) {
          msg[i + j] ^= gfMul(gen[j], factor);
        }
      }
    }
    return msg.slice(data.length);
  }

  /* Version specs for Error Correction Level L (versions 1..10):
     [version, size, totalDataBytes, ecBytesPerBlock, blockDataCounts[]] */
  var VERSIONS = [
    null,
    [1, 21, 19, 7, [19]],
    [2, 25, 34, 10, [34]],
    [3, 29, 55, 15, [55]],
    [4, 33, 80, 20, [80]],
    [5, 37, 108, 26, [108]],
    [6, 41, 136, 18, [68, 68]],
    [7, 45, 156, 20, [78, 78]],
    [8, 49, 194, 24, [97, 97]],
    [9, 53, 232, 30, [116, 116]],
    [10, 57, 274, 18, [68, 68, 69, 69]]
  ];

  var ALIGN_POS = [
    null,
    [],
    [6, 18],
    [6, 22],
    [6, 26],
    [6, 30],
    [6, 34],
    [6, 22, 38],
    [6, 24, 42],
    [6, 26, 46],
    [6, 28, 50]
  ];

  var VERSION_BITS = {
    7: 0x07c94,
    8: 0x085bc,
    9: 0x09a99,
    10: 0x0a4d3
  };

  var FORMAT_BITS_L = [
    0x77c4, 0x72f3, 0x7daa, 0x789d, 0x662f, 0x6318, 0x6c41, 0x6976
  ];

  function toUtf8Bytes(str) {
    var bytes = [];
    var i, c, c2;
    for (i = 0; i < str.length; i++) {
      c = str.charCodeAt(i);
      if (c < 128) {
        bytes.push(c);
      } else if (c < 2048) {
        bytes.push(192 | (c >> 6));
        bytes.push(128 | (c & 63));
      } else if (c >= 0xd800 && c <= 0xdbff && i + 1 < str.length) {
        c2 = str.charCodeAt(i + 1);
        var cp = 0x10000 + (((c & 0x3ff) << 10) | (c2 & 0x3ff));
        bytes.push(240 | (cp >> 18));
        bytes.push(128 | ((cp >> 12) & 63));
        bytes.push(128 | ((cp >> 6) & 63));
        bytes.push(128 | (cp & 63));
        i++;
      } else {
        bytes.push(224 | (c >> 12));
        bytes.push(128 | ((c >> 6) & 63));
        bytes.push(128 | (c & 63));
      }
    }
    return bytes;
  }

  function pushBits(buf, val, len) {
    var i;
    for (i = len - 1; i >= 0; i--) {
      buf.push((val >> i) & 1);
    }
  }

  function encodeData(bytes) {
    var v, spec, countBits, neededBytes, bits, i, padIdx;
    for (v = 1; v <= 10; v++) {
      spec = VERSIONS[v];
      countBits = v >= 10 ? 16 : 8;
      neededBytes = Math.ceil((4 + countBits + bytes.length * 8) / 8);
      if (neededBytes <= spec[2]) {
        break;
      }
    }
    if (v > 10) {
      /* Truncate ultra-long URLs defensively only if >270 bytes */
      bytes = bytes.slice(0, 270);
      v = 10;
      spec = VERSIONS[10];
    }

    bits = [];
    countBits = v >= 10 ? 16 : 8;
    pushBits(bits, 4, 4); /* Byte mode */
    pushBits(bits, bytes.length, countBits);
    for (i = 0; i < bytes.length; i++) {
      pushBits(bits, bytes[i], 8);
    }

    var capBits = spec[2] * 8;
    var term = Math.min(4, capBits - bits.length);
    for (i = 0; i < term; i++) bits.push(0);
    while (bits.length % 8 !== 0) bits.push(0);

    var dataBytes = [];
    for (i = 0; i < bits.length; i += 8) {
      var b = 0;
      var k;
      for (k = 0; k < 8; k++) b = (b << 1) | bits[i + k];
      dataBytes.push(b);
    }
    padIdx = 0;
    while (dataBytes.length < spec[2]) {
      dataBytes.push(padIdx % 2 === 0 ? 236 : 17);
      padIdx++;
    }

    /* Split into RS blocks & interleave */
    var ecLen = spec[3];
    var blockSizes = spec[4];
    var dataBlocks = [];
    var ecBlocks = [];
    var offset = 0;
    for (i = 0; i < blockSizes.length; i++) {
      var slice = dataBytes.slice(offset, offset + blockSizes[i]);
      offset += blockSizes[i];
      dataBlocks.push(slice);
      ecBlocks.push(rsEncode(slice, ecLen));
    }

    var out = [];
    var maxData = 0;
    for (i = 0; i < blockSizes.length; i++) {
      if (blockSizes[i] > maxData) maxData = blockSizes[i];
    }
    var j;
    for (i = 0; i < maxData; i++) {
      for (j = 0; j < dataBlocks.length; j++) {
        if (i < dataBlocks[j].length) out.push(dataBlocks[j][i]);
      }
    }
    for (i = 0; i < ecLen; i++) {
      for (j = 0; j < ecBlocks.length; j++) {
        out.push(ecBlocks[j][i]);
      }
    }
    return { version: v, size: spec[1], codewords: out };
  }

  function createMatrix(size) {
    var m = new Array(size);
    var r, c;
    for (r = 0; r < size; r++) {
      m[r] = new Array(size);
      for (c = 0; c < size; c++) m[r][c] = null;
    }
    return m;
  }

  function placeFinder(m, row, col) {
    var size = m.length;
    var r, c, rr, cc, onBorder;
    for (r = -1; r <= 7; r++) {
      for (c = -1; c <= 7; c++) {
        rr = row + r;
        cc = col + c;
        if (rr < 0 || rr >= size || cc < 0 || cc >= size) continue;
        onBorder = r === -1 || r === 7 || c === -1 || c === 7;
        if (onBorder) {
          m[rr][cc] = 0;
        } else if (
          r === 0 || r === 6 || c === 0 || c === 6 ||
          (r >= 2 && r <= 4 && c >= 2 && c <= 4)
        ) {
          m[rr][cc] = 1;
        } else {
          m[rr][cc] = 0;
        }
      }
    }
  }

  function placeAlignment(m, row, col) {
    var r, c;
    for (r = -2; r <= 2; r++) {
      for (c = -2; c <= 2; c++) {
        if (Math.abs(r) === 2 || Math.abs(c) === 2 || (r === 0 && c === 0)) {
          m[row + r][col + c] = 1;
        } else {
          m[row + r][col + c] = 0;
        }
      }
    }
  }

  function placeFixedPatterns(m, version) {
    var size = m.length;
    var i, j, pos, r, c;
    placeFinder(m, 0, 0);
    placeFinder(m, 0, size - 7);
    placeFinder(m, size - 7, 0);

    for (i = 8; i < size - 8; i++) {
      if (m[6][i] === null) m[6][i] = i % 2 === 0 ? 1 : 0;
      if (m[i][6] === null) m[i][6] = i % 2 === 0 ? 1 : 0;
    }

    pos = ALIGN_POS[version];
    for (i = 0; i < pos.length; i++) {
      for (j = 0; j < pos.length; j++) {
        r = pos[i];
        c = pos[j];
        if (m[r][c] === null) {
          placeAlignment(m, r, c);
        }
      }
    }

    /* Dark module */
    m[size - 8][8] = 1;

    /* Reserve format info cells */
    for (i = 0; i < 9; i++) {
      if (m[8][i] === null) m[8][i] = 0;
      if (m[i][8] === null) m[i][8] = 0;
    }
    for (i = 0; i < 8; i++) {
      if (m[8][size - 1 - i] === null) m[8][size - 1 - i] = 0;
      if (m[size - 1 - i][8] === null) m[size - 1 - i][8] = 0;
    }

    /* Place version info if version >= 7 */
    if (version >= 7) {
      var vbits = VERSION_BITS[version];
      var bitIdx = 0;
      for (i = 0; i < 6; i++) {
        for (j = 0; j < 3; j++) {
          var bit = (vbits >> bitIdx) & 1;
          m[i][size - 11 + j] = bit;
          m[size - 11 + j][i] = bit;
          bitIdx++;
        }
      }
    }
  }

  function cloneMatrix(m) {
    var out = new Array(m.length);
    var r;
    for (r = 0; r < m.length; r++) out[r] = m[r].slice(0);
    return out;
  }

  function maskBit(maskId, r, c) {
    if (maskId === 0) return (r + c) % 2 === 0;
    if (maskId === 1) return r % 2 === 0;
    if (maskId === 2) return c % 3 === 0;
    if (maskId === 3) return (r + c) % 3 === 0;
    if (maskId === 4) return (Math.floor(r / 2) + Math.floor(c / 3)) % 2 === 0;
    if (maskId === 5) return ((r * c) % 2) + ((r * c) % 3) === 0;
    if (maskId === 6) return (((r * c) % 2) + ((r * c) % 3)) % 2 === 0;
    return (((r + c) % 2) + ((r * c) % 3)) % 2 === 0;
  }

  function applyFormat(m, maskId) {
    var size = m.length;
    var f = FORMAT_BITS_L[maskId];
    var i, bit;
    for (i = 0; i < 15; i++) {
      bit = (f >> i) & 1;
      if (i < 6) m[i][8] = bit;
      else if (i < 8) m[i + 1][8] = bit;
      else m[size - 15 + i][8] = bit;

      if (i < 8) m[8][size - 1 - i] = bit;
      else if (i < 9) m[8][15 - i] = bit;
      else m[8][15 - i - 1] = bit;
    }
    m[size - 8][8] = 1;
  }

  function placeDataAndMask(baseMatrix, codewords, maskId) {
    var m = cloneMatrix(baseMatrix);
    var size = m.length;
    var bits = [];
    var i, b;
    for (i = 0; i < codewords.length; i++) {
      for (b = 7; b >= 0; b--) {
        bits.push((codewords[i] >> b) & 1);
      }
    }

    var bitIdx = 0;
    var up = true;
    var col = size - 1;
    var row, step, cc, val;

    while (col > 0) {
      if (col === 6) col--;
      for (step = 0; step < size; step++) {
        row = up ? size - 1 - step : step;
        for (cc = 0; cc < 2; cc++) {
          var c = col - cc;
          if (baseMatrix[row][c] === null) {
            val = bitIdx < bits.length ? bits[bitIdx] : 0;
            bitIdx++;
            if (maskBit(maskId, row, c)) val = val ^ 1;
            m[row][c] = val;
          }
        }
      }
      up = !up;
      col -= 2;
    }

    applyFormat(m, maskId);
    return m;
  }

  function penaltyScore(m) {
    var size = m.length;
    var score = 0;
    var r, c, run, last, dark;

    /* Rule 1: horizontal & vertical runs >= 5 */
    for (r = 0; r < size; r++) {
      run = 0;
      last = -1;
      for (c = 0; c < size; c++) {
        if (m[r][c] === last) {
          run++;
        } else {
          if (run >= 5) score += 3 + (run - 5);
          last = m[r][c];
          run = 1;
        }
      }
      if (run >= 5) score += 3 + (run - 5);
    }
    for (c = 0; c < size; c++) {
      run = 0;
      last = -1;
      for (r = 0; r < size; r++) {
        if (m[r][c] === last) {
          run++;
        } else {
          if (run >= 5) score += 3 + (run - 5);
          last = m[r][c];
          run = 1;
        }
      }
      if (run >= 5) score += 3 + (run - 5);
    }

    /* Rule 2: 2x2 blocks */
    for (r = 0; r < size - 1; r++) {
      for (c = 0; c < size - 1; c++) {
        var v = m[r][c];
        if (v === m[r][c + 1] && v === m[r + 1][c] && v === m[r + 1][c + 1]) {
          score += 3;
        }
      }
    }

    /* Rule 4: dark ratio */
    dark = 0;
    for (r = 0; r < size; r++) {
      for (c = 0; c < size; c++) {
        if (m[r][c] === 1) dark++;
      }
    }
    var pct = (dark * 100) / (size * size);
    score += Math.floor(Math.abs(pct - 50) / 5) * 10;
    return score;
  }

  function generateMatrix(text) {
    var bytes = toUtf8Bytes(String(text || ""));
    var enc = encodeData(bytes);
    var base = createMatrix(enc.size);
    placeFixedPatterns(base, enc.version);

    var bestMatrix = null;
    var bestScore = 1e9;
    var maskId, candidate, sc;
    for (maskId = 0; maskId < 8; maskId++) {
      candidate = placeDataAndMask(base, enc.codewords, maskId);
      sc = penaltyScore(candidate);
      if (sc < bestScore) {
        bestScore = sc;
        bestMatrix = candidate;
      }
    }
    return bestMatrix;
  }

  function renderSVG(text, pixelSize) {
    var m = generateMatrix(text);
    var size = m.length;
    var quiet = 3;
    var total = size + quiet * 2;
    var px = pixelSize || 180;
    var rects = [];
    var r, c;
    for (r = 0; r < size; r++) {
      for (c = 0; c < size; c++) {
        if (m[r][c] === 1) {
          rects.push(
            '<rect x="' + (c + quiet) + '" y="' + (r + quiet) + '" width="1" height="1" fill="#000000"/>'
          );
        }
      }
    }
    return (
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + total + " " + total + '" ' +
      'width="' + px + '" height="' + px + '" shape-rendering="crispEdges">' +
      '<rect x="0" y="0" width="' + total + '" height="' + total + '" fill="#FFFFFF"/>' +
      rects.join("") +
      "</svg>"
    );
  }

  root.BrujulaQR = {
    generateMatrix: generateMatrix,
    renderSVG: renderSVG
  };
})(window);
