// Exact Call of Duty 2 v1.3 Engine Binary Oracle Validator
// Ported directly from CoD2rev_Server (com_bsp_load_obj.cpp, cm_load_obj.cpp)
// and CoD DirectX Client Renderer (r_bsp_load_obj.cpp) + Material/IWi Reader.

#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include <cmath>
#include <cfloat>
#include <cassert>
#include <vector>
#include <string>
#include <fstream>
#include <algorithm>

#pragma pack(push, 1)
struct lump_t {
    uint32_t filelen;
    uint32_t fileofs;
};

struct dheader_t {
    uint32_t ident;
    uint32_t version;
    lump_t lumps[39];
};

struct dmaterial_t {
    char material[64];
    uint32_t surfaceFlags;
    uint32_t contentFlags;
};

struct dplane_t {
    float normal[3];
    float dist;
};

struct dbrush_t {
    int16_t numSides;
    int16_t materialNum;
};

struct dbrushside_t {
    union {
        int32_t planeNum;
        float bound;
    };
    int32_t materialNum;
};

struct DiskTriangleSoup {
    uint16_t materialIndex;
    uint16_t lightmapIndex;
    uint32_t firstVertex;
    uint16_t vertexCount;
    uint16_t indexCount;
    uint32_t firstIndex;
};

struct DiskGfxVertex {
    float xyz[3];
    float normal[3];
    uint8_t color[4];
    float texCoord[2];
    float lmapCoord[2];
    float tangent[3];
    float binormal[3];
};

struct DiskGfxCullGroup {
    float mins[3];
    float maxs[3];
    int32_t firstSurface;
    int32_t surfaceCount;
};

struct DiskGfxAabbTree {
    int32_t firstSurface;
    int32_t surfaceCount;
    int32_t childCount;
};

struct DiskGfxCellV14 {
    float mins[3];
    float maxs[3];
    int32_t aabbTreeIndex;
    int32_t firstPortal;
    int32_t portalCount;
    int32_t firstCullGroup;
    int32_t cullGroupCount;
    int32_t unused0;
    int32_t unused1;
};

struct dnode_t {
    int32_t planeNum;
    int32_t children[2];
    int32_t mins[3];
    int32_t maxs[3];
};

struct DiskLeafCollision {
    int32_t cluster;
    int32_t area;
    int32_t firstCollAabbIndex;
    int32_t collAabbCount;
    int32_t firstLeafBrush;
    int32_t numLeafBrushes;
    int32_t cellNum;
    int32_t firstLightIndex;
    int32_t numLights;
};

struct DiskBrushModel {
    float mins[3];
    float maxs[3];
    uint32_t firstTriangle;
    uint32_t numTriangles;
    uint32_t firstSurface;
    uint32_t numSurfaces;
    uint32_t firstBrush;
    uint32_t numBrushes;
};
#pragma pack(pop)

struct CBrush {
    float mins[3];
    float maxs[3];
    int contents;
    int numsides;
};

static std::vector<uint8_t> g_buf;
static const dheader_t* g_hdr = nullptr;

static const uint8_t* GetLump(int type, size_t elemSize, int& count) {
    uint32_t ofs = g_hdr->lumps[type].fileofs;
    uint32_t len = g_hdr->lumps[type].filelen;
    // Exact retail CoD2 1.3 R_GetLumpElemCount checks (ofs < 4) & (ofs + len > fileSize) EVEN when len == 0!
    if (ofs < 4) {
        fprintf(stderr, "FATAL: LoadMap: funny lump offset on lump %d (ofs=%u < 4)\n", type, ofs);
        exit(1);
    }
    if (ofs + len > g_buf.size()) {
        fprintf(stderr, "FATAL: LoadMap: lump %d extends past end of file (%u + %u > %zu)\n", type, ofs, len, g_buf.size());
        exit(1);
    }
    if (len == 0) {
        count = 0;
        return nullptr;
    }
    if (len % elemSize != 0) {
        fprintf(stderr, "FATAL: LoadMap: lump %d funny size (%u %% %zu != 0)\n", type, len, elemSize);
        exit(1);
    }
    count = (int)(len / elemSize);
    return g_buf.data() + ofs;
}

// Exact CMod_GetPartitionScore & CMod_PartionLeafBrushes_r simulation from CoD2 cm_load_obj.cpp!
static float GetPartitionScore(
    const std::vector<CBrush>& brushes,
    const uint16_t* leafBrushes,
    int numLeafBrushes,
    int axis,
    const float mins[3],
    const float maxs[3],
    float* dist
) {
    int rightBrushCount = -1;
    int leftBrushCount = -1;
    float mn = -FLT_MAX;
    float mx = FLT_MAX;

    for (int k = 0; k < numLeafBrushes; k++) {
        const CBrush& b = brushes[leafBrushes[k]];
        if (b.mins[axis] < *dist) {
            if (*dist >= b.maxs[axis]) {
                leftBrushCount++;
                if (b.maxs[axis] > mn) mn = b.maxs[axis];
            }
        } else {
            rightBrushCount++;
            if (mx > b.mins[axis]) mx = b.mins[axis];
        }
    }
    if (!(mn <= *dist && *dist <= mx)) {
        fprintf(stderr, "FATAL: CMod_GetPartitionScore assert failed: mn=%f dist=%f mx=%f\n", mn, *dist, mx);
        exit(1);
    }
    *dist = (mn + mx) * 0.5f;
    if (std::min(leftBrushCount, rightBrushCount) <= 0) return 0.0f;
    return std::min(leftBrushCount, rightBrushCount) * std::min(mx - mins[axis], maxs[axis] - mn);
}

static int PartitionLeafBrushes_r(
    const std::vector<CBrush>& brushes,
    std::vector<uint16_t>& lb_work,
    int startIdx,
    int numLeafBrushes,
    const float mins[3],
    const float maxs[3]
) {
    assert(numLeafBrushes > 0);
    float bestScore = 0.0f;
    int axis = -1;
    float dist = 0.0f;

    for (int testAxis = 0; testAxis < 3; testAxis++) {
        for (int k = 0; k < numLeafBrushes; k++) {
            const CBrush& b = brushes[lb_work[startIdx + k]];
            float td1 = b.mins[testAxis];
            float s1 = GetPartitionScore(brushes, &lb_work[startIdx], numLeafBrushes, testAxis, mins, maxs, &td1);
            if (s1 > bestScore) { bestScore = s1; axis = testAxis; dist = td1; }

            float td2 = b.maxs[testAxis];
            float s2 = GetPartitionScore(brushes, &lb_work[startIdx], numLeafBrushes, testAxis, mins, maxs, &td2);
            if (s2 > bestScore) { bestScore = s2; axis = testAxis; dist = td2; }
        }
    }

    int nodesCreated = 1;
    if (axis >= 0) {
        std::vector<uint16_t> copy(lb_work.begin() + startIdx, lb_work.begin() + startIdx + numLeafBrushes);
        int curOut = startIdx;
        int straddleCnt = 0;
        for (int k = 0; k < numLeafBrushes; k++) {
            uint16_t bid = copy[k];
            if (brushes[bid].mins[axis] < dist && dist < brushes[bid].maxs[axis]) {
                lb_work[curOut++] = bid;
                straddleCnt++;
            }
        }
        if (straddleCnt > 0) {
            nodesCreated += PartitionLeafBrushes_r(brushes, lb_work, startIdx, straddleCnt, mins, maxs);
        }

        float range = FLT_MAX;
        for (int side = 0; side < 2; side++) {
            int sideStart = curOut;
            int sideCnt = 0;
            for (int k = 0; k < numLeafBrushes; k++) {
                uint16_t bid = copy[k];
                const CBrush& b = brushes[bid];
                if (side) {
                    if (b.maxs[axis] > dist) continue;
                    range = std::min(range, dist - b.maxs[axis]);
                } else {
                    if (dist > b.mins[axis]) continue;
                    range = std::min(range, b.mins[axis] - dist);
                }
                lb_work[curOut++] = bid;
                sideCnt++;
            }
            assert(sideCnt > 0);
            float cmins[3] = {mins[0], mins[1], mins[2]};
            float cmaxs[3] = {maxs[0], maxs[1], maxs[2]};
            if (side) cmaxs[axis] = dist - range;
            else      cmins[axis] = dist + range;
            nodesCreated += PartitionLeafBrushes_r(brushes, lb_work, sideStart, sideCnt, cmins, cmaxs);
        }
        return nodesCreated;
    }

    int contents = 0;
    for (int k = 0; k < numLeafBrushes; k++) {
        contents |= brushes[lb_work[startIdx + k]].contents;
    }
    if (contents == 0) {
        fprintf(stderr, "FATAL: CMod_PartionLeafBrushes_r leaf node has 0 contents!\n");
        exit(1);
    }
    return nodesCreated;
}

// Client R_SortNodes_r simulation
struct MNodeLoad {
    int planeIndex;
    int children[2];
    int cellIndex;
};

static void SetParentAndCell_r(std::vector<MNodeLoad>& nodes, int idx, int nodeCount) {
    if (idx >= nodeCount) return;
    SetParentAndCell_r(nodes, nodes[idx].children[0], nodeCount);
    SetParentAndCell_r(nodes, nodes[idx].children[1], nodeCount);
    nodes[idx].cellIndex = -2;
    int c0 = nodes[nodes[idx].children[0]].cellIndex;
    int c1 = nodes[nodes[idx].children[1]].cellIndex;
    if (c0 == c1) nodes[idx].cellIndex = c0;
}

static unsigned int CountNodes_r(const std::vector<MNodeLoad>& nodes, int idx) {
    if (nodes[idx].cellIndex != -2) return 1;
    return CountNodes_r(nodes, nodes[idx].children[0]) + CountNodes_r(nodes, nodes[idx].children[1]) + 2;
}

int main(int argc, char** argv) {
    if (argc < 2) {
        fprintf(stderr, "Usage: %s <path_to.d3dbsp>\n", argv[0]);
        return 1;
    }
    std::ifstream f(argv[1], std::ios::binary | std::ios::ate);
    if (!f.is_open()) {
        fprintf(stderr, "Cannot open %s\n", argv[1]);
        return 1;
    }
    size_t sz = f.tellg();
    f.seekg(0);
    g_buf.resize(sz);
    f.read((char*)g_buf.data(), sz);

    assert(sz >= sizeof(dheader_t));
    g_hdr = (const dheader_t*)g_buf.data();
    if (g_hdr->ident != 0x50534249 || g_hdr->version != 4) {
        fprintf(stderr, "FATAL: Bad IBSP magic/version: 0x%x v%u\n", g_hdr->ident, g_hdr->version);
        return 1;
    }

    int matCount = 0, planeCount = 0, brushCount = 0, sideCount = 0;
    const auto* mats = (const dmaterial_t*)GetLump(0, sizeof(dmaterial_t), matCount);
    const auto* planes = (const dplane_t*)GetLump(4, sizeof(dplane_t), planeCount);
    const auto* sides = (const dbrushside_t*)GetLump(5, sizeof(dbrushside_t), sideCount);
    const auto* brushes = (const dbrush_t*)GetLump(6, sizeof(dbrush_t), brushCount);
    assert(matCount > 0 && matCount < 1024);
    assert(planeCount > 0);
    assert(brushCount > 0);

    int extraSides = sideCount - 6 * brushCount;
    assert(extraSides >= 0);

    std::vector<CBrush> cbrushes(brushCount);
    int sCursor = 0;
    for (int i = 0; i < brushCount; i++) {
        int ns = brushes[i].numSides - 6;
        assert(ns >= 0);
        cbrushes[i].numsides = ns;
        for (int ax = 0; ax < 3; ax++) {
            cbrushes[i].mins[ax] = sides[sCursor].bound;
            assert(sides[sCursor].materialNum >= 0 && sides[sCursor].materialNum < matCount);
            sCursor++;
            cbrushes[i].maxs[ax] = sides[sCursor].bound;
            assert(sides[sCursor].materialNum >= 0 && sides[sCursor].materialNum < matCount);
            sCursor++;
            if (!(cbrushes[i].mins[ax] < cbrushes[i].maxs[ax])) {
                fprintf(stderr, "FATAL: Brush %d degenerate on axis %d: %f >= %f\n", i, ax, cbrushes[i].mins[ax], cbrushes[i].maxs[ax]);
                return 1;
            }
        }
        for (int k = 0; k < ns; k++) {
            assert(sides[sCursor].planeNum >= 0 && sides[sCursor].planeNum < planeCount);
            assert(sides[sCursor].materialNum >= 0 && sides[sCursor].materialNum < matCount);
            sCursor++;
        }
        int mnum = brushes[i].materialNum;
        assert(mnum >= 0 && mnum < matCount);
        cbrushes[i].contents = mats[mnum].contentFlags & ~(0x20000000 | 0x00000004);
    }
    assert(sCursor == sideCount);

    // LeafBrushes & Leafs partition test
    int lbCount = 0, leafCount = 0, nodeCount = 0, modelCount = 0;
    const auto* lbs = (const uint32_t*)GetLump(27, sizeof(uint32_t), lbCount);
    const auto* leafs = (const DiskLeafCollision*)GetLump(26, sizeof(DiskLeafCollision), leafCount);
    const auto* nodes = (const dnode_t*)GetLump(25, sizeof(dnode_t), nodeCount);
    const auto* models = (const DiskBrushModel*)GetLump(35, sizeof(DiskBrushModel), modelCount);
    assert(leafCount > 0 && nodeCount > 0 && modelCount > 0);

    std::vector<uint16_t> lb16(lbCount);
    for (int i = 0; i < lbCount; i++) {
        assert(lbs[i] < (uint32_t)brushCount);
        lb16[i] = (uint16_t)lbs[i];
    }

    int totalPartitionNodes = 0;
    for (int i = 0; i < leafCount; i++) {
        int nlb = leafs[i].numLeafBrushes;
        int flb = leafs[i].firstLeafBrush;
        if (nlb == 0) continue;
        assert(flb >= 0 && flb + nlb <= lbCount);
        float lmin[3] = {FLT_MAX, FLT_MAX, FLT_MAX};
        float lmax[3] = {-FLT_MAX, -FLT_MAX, -FLT_MAX};
        for (int k = 0; k < nlb; k++) {
            const CBrush& b = cbrushes[lb16[flb + k]];
            for (int ax = 0; ax < 3; ax++) {
                lmin[ax] = std::min(lmin[ax], b.mins[ax]);
                lmax[ax] = std::max(lmax[ax], b.maxs[ax]);
            }
        }
        std::vector<uint16_t> work(lb16.begin() + flb, lb16.begin() + flb + nlb);
        totalPartitionNodes += PartitionLeafBrushes_r(cbrushes, work, 0, nlb, lmin, lmax);
    }

    // Submodel brush partition test
    for (int m = 1; m < modelCount; m++) {
        int nb = models[m].numBrushes;
        int fb = models[m].firstBrush;
        assert(nb > 0 && fb + nb <= brushCount);
        std::vector<uint16_t> work(nb);
        float lmin[3] = {FLT_MAX, FLT_MAX, FLT_MAX}, lmax[3] = {-FLT_MAX, -FLT_MAX, -FLT_MAX};
        for (int k = 0; k < nb; k++) {
            work[k] = (uint16_t)(fb + k);
            for (int ax = 0; ax < 3; ax++) {
                lmin[ax] = std::min(lmin[ax], cbrushes[fb + k].mins[ax]);
                lmax[ax] = std::max(lmax[ax], cbrushes[fb + k].maxs[ax]);
            }
        }
        totalPartitionNodes += PartitionLeafBrushes_r(cbrushes, work, 0, nb, lmin, lmax);
    }

    // Client Renderer Surfaces, Lightmap, LightGrid, Cells & Node Sorting test
    int lmapBytes = 0, lgEntryCount = 0, lgColorCount = 0;
    int soupCount = 0, vertCount = 0, idxCount = 0, cellCount = 0, cgCount = 0, cgiCount = 0, aabbCount = 0;
    GetLump(1, 1, lmapBytes);
    assert(lmapBytes >= 4 * 1024 * 1024 && (lmapBytes % (4 * 1024 * 1024)) == 0);
    int diskLmapCount = lmapBytes / (4 * 1024 * 1024);
    assert(diskLmapCount >= 1 && diskLmapCount <= 31);

    // LightGrid Lump 2 (8-byte entries) & Lump 3 (24-byte colors)
    #pragma pack(push, 1)
    struct DiskLightGridEntry {
        uint32_t key;
        uint8_t low;
        uint8_t occMask;
        uint16_t colorIdx;
    };
    #pragma pack(pop)
    static_assert(sizeof(DiskLightGridEntry) == 8, "LightGridEntry must be 8 bytes");
    const auto* lgEntries = (const DiskLightGridEntry*)GetLump(2, sizeof(DiskLightGridEntry), lgEntryCount);
    GetLump(3, 24, lgColorCount);
    assert(lgEntryCount > 0 && lgColorCount > 0);
    for (int i = 0; i < lgEntryCount; i++) {
        assert((lgEntries[i].low & 2) == 0);  // bit 1 MUST be 0 in CoD2 IBSP v4
        assert(lgEntries[i].colorIdx < (uint16_t)lgColorCount);
        if (i > 0) {
            uint64_t prev = ((uint64_t)lgEntries[i - 1].key << 8) | (lgEntries[i - 1].low & 0xFE);
            uint64_t cur  = ((uint64_t)lgEntries[i].key << 8) | (lgEntries[i].low & 0xFE);
            assert(cur > prev);  // Strictly ascending for binary search in RB_GetLightingAtPoint!
        }
    }

    const auto* soups = (const DiskTriangleSoup*)GetLump(7, sizeof(DiskTriangleSoup), soupCount);
    const auto* verts = (const DiskGfxVertex*)GetLump(8, sizeof(DiskGfxVertex), vertCount);
    const auto* indices = (const uint16_t*)GetLump(9, sizeof(uint16_t), idxCount);
    GetLump(10, sizeof(DiskGfxCullGroup), cgCount);
    GetLump(11, sizeof(int32_t), cgiCount);
    int pvCount = 0, occCount = 0, occPlCount = 0, occEdCount = 0, occIdxCount = 0, portalCount = 0;
    GetLump(17, 12, pvCount);
    GetLump(18, 20, occCount);
    GetLump(19, 4, occPlCount);
    GetLump(20, 4, occEdCount);
    GetLump(21, 2, occIdxCount);
    GetLump(22, sizeof(DiskGfxAabbTree), aabbCount);
    const auto* cells = (const DiskGfxCellV14*)GetLump(23, sizeof(DiskGfxCellV14), cellCount);
    GetLump(24, 16, portalCount);
    (void)planes; (void)pvCount; (void)occCount; (void)occPlCount; (void)occEdCount; (void)occIdxCount; (void)portalCount;
    assert(soupCount > 0 && vertCount > 0 && idxCount > 0 && cellCount == 1 && aabbCount >= 1);
    assert((cgCount == 0 && cgiCount == 0 && cells[0].cullGroupCount == 0) || (cgCount > 0 && cgiCount > 0));

    int origLmapCount = 0;
    int ccwCount = 0;
    for (int s = 0; s < soupCount; s++) {
        assert(soups[s].materialIndex < matCount);
        assert(soups[s].lightmapIndex < diskLmapCount || soups[s].lightmapIndex == 31);
        if (soups[s].lightmapIndex != 31 && origLmapCount <= soups[s].lightmapIndex) {
            origLmapCount = soups[s].lightmapIndex + 1;
        }
        assert(soups[s].firstVertex + soups[s].vertexCount <= (uint32_t)vertCount);
        assert(soups[s].indexCount > 0 && soups[s].indexCount <= 32767 && soups[s].indexCount % 3 == 0);
        assert(soups[s].firstIndex + soups[s].indexCount <= (uint32_t)idxCount);
        for (int k = 0; k < soups[s].indexCount; k += 3) {
            uint16_t i0 = indices[soups[s].firstIndex + k];
            uint16_t i1 = indices[soups[s].firstIndex + k + 1];
            uint16_t i2 = indices[soups[s].firstIndex + k + 2];
            assert(i0 < soups[s].vertexCount && i1 < soups[s].vertexCount && i2 < soups[s].vertexCount);
            const DiskGfxVertex& v0 = verts[soups[s].firstVertex + i0];
            const DiskGfxVertex& v1 = verts[soups[s].firstVertex + i1];
            const DiskGfxVertex& v2 = verts[soups[s].firstVertex + i2];
            float e1x = v1.xyz[0] - v0.xyz[0], e1y = v1.xyz[1] - v0.xyz[1], e1z = v1.xyz[2] - v0.xyz[2];
            float e2x = v2.xyz[0] - v0.xyz[0], e2y = v2.xyz[1] - v0.xyz[1], e2z = v2.xyz[2] - v0.xyz[2];
            float cx = e1y * e2z - e1z * e2y;
            float cy = e1z * e2x - e1x * e2z;
            float cz = e1x * e2y - e1y * e2x;
            float dotN = cx * v0.normal[0] + cy * v0.normal[1] + cz * v0.normal[2];
            if (dotN >= 0.0f) ccwCount++;
        }
    }
    if (ccwCount > 0) {
        fprintf(stderr, "FATAL: %d triangles have CCW winding (CoD2 IBSP v4 requires 100%% CW winding)!\n", ccwCount);
        return 1;
    }
    assert(origLmapCount == diskLmapCount);

    std::vector<MNodeLoad> mnodes(nodeCount + leafCount);
    for (int i = 0; i < nodeCount; i++) {
        mnodes[i].planeIndex = nodes[i].planeNum;
        for (int c = 0; c < 2; c++) {
            int ch = nodes[i].children[c];
            mnodes[i].children[c] = (ch < 0) ? (nodeCount - ch - 1) : ch;
            assert(mnodes[i].children[c] >= 0 && mnodes[i].children[c] < nodeCount + leafCount);
        }
    }
    for (int i = 0; i < leafCount; i++) {
        mnodes[nodeCount + i].cellIndex = leafs[i].cellNum;
    }
    SetParentAndCell_r(mnodes, 0, nodeCount);
    unsigned int rNodeShorts = CountNodes_r(mnodes, 0);

    printf("[ORACLE PASS] CoD2 1.3 CM_LoadMapFromBsp + R_LoadWorldInternal VALIDATED!\n");
    printf("  Materials=%d, Planes=%d, Brushes=%d (Submodels=%d), Leafs=%d, LeafBrushNodes=%d\n",
           matCount, planeCount, brushCount, modelCount - 1, leafCount, totalPartitionNodes);
    printf("  Surfaces=%d, Vertices=%d, Triangles=%d (100%% CW), Lightmap=%d KB, LightGrid=%d pts (%d colors), GfxNodes=%u\n",
           soupCount, vertCount, idxCount / 3, lmapBytes / 1024, lgEntryCount, lgColorCount, rNodeShorts);
    return 0;
}
