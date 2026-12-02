/* Original: C:\trees\cod3-pc\cod3-modtools\cod3src\src\gfx_d3d\r_bsp_load_obj.cpp */

#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "q_shared.h"
#include "q_parse.h"
#include "assertive.h"
#include "legacy_crt.h"
#include "sort_vc8.h"
#include "com_math.h"
#include "com_vector.h"
#include "com_math_anglevectors.h"
#include "com_pack.h"
#include "com_memory.h"
#include "com_shared.h"
#include "com_bsp.h"
#include "com_bsp_api.h"
#include "com_bsp_load_obj.h"
#include "cm_local.h"
#include "cm_load_obj.h"
#include "linker.h"
#include "linker_pc.h"
#include "DynEntity_load_obj.h"
#include "xmodel.h"
#include "r_bsp.h"
#include "r_image.h"
#include "r_image_load_obj.h"
#include "r_light.h"
#include "r_light_load_obj.h"
#include "r_material.h"
#include "r_outdoor.h"
#include "r_primarylights.h"
#include "r_reflection_probe.h"
#include "r_sky_load_obj.h"
#include "r_staticmodel_load_obj.h"
#include "r_staticmodelcache_load_obj.h"
#include "r_utils.h"
#include "rb_light.h"
#include "r_bsp_load_obj.h"


#define MAX_MAP_MATERIALS               1224
#define MAX_MAP_LIGHTGRID_POINTS        0x100000
#define MAX_MAP_LIGHTGRID_ROWDATA       0x40000

#define WORLD_SIZE                      0x40000
#define GFX_LIGHTGRID_BITS_XY           5
#define GFX_LIGHTGRID_SAMPLE_COUNT      56

#define MAX_SPAWN_VARS                  64

#define PRIMARY_LIGHT_NONE              0
#define PRIMARY_LIGHT_SUN               1

#define SORTKEY_DECAL                   24


struct DiskGfxReflectionProbe11
{
    vec3_t          origin;                         /* +0x00 */
    byte            pixels[131064];                 /* +0x0c */
};                                                  /* sizeof == 0x20004 */

struct DiskLightGridHeader
{
    unsigned short  mins[3];                        /* +0x00 */
    unsigned short  maxs[3];                        /* +0x06 */
    unsigned int    rowAxis;                        /* +0x0c */
    unsigned int    colAxis;                        /* +0x10 */
    unsigned short  rowDataStart[1];                /* +0x14 */
};

struct VertUsage
{
    unsigned int    index;                          /* +0x00 */
    VertUsage      *next;                           /* +0x04 */
};                                                  /* sizeof == 0x08 */

struct DiskLightRegion
{
    byte            hullCount;                      /* +0x00 */
};                                                  /* sizeof == 0x01 */

struct DiskLightRegionHull
{
    float           kdopMidPoint[9];                /* +0x00 */
    float           kdopHalfSize[9];                /* +0x24 */
    unsigned int    axisCount;                      /* +0x48 */
};                                                  /* sizeof == 0x4c */

struct DiskGfxAabbTree
{
    unsigned int    firstSurface;                   /* +0x00 */
    unsigned int    surfaceCount;                   /* +0x04 */
    unsigned int    childCount;                     /* +0x08 */
};                                                  /* sizeof == 0x0c */

struct DiskGfxCell
{
    vec3_t          mins;                           /* +0x00 */
    vec3_t          maxs;                           /* +0x0c */
    ushort          aabbTreeIndex[2];               /* +0x18 */
    int             firstPortal;                    /* +0x1c */
    int             portalCount;                    /* +0x20 */
    int             firstCullGroup;                 /* +0x24 */
    int             cullGroupCount;                 /* +0x28 */
    byte            reflectionProbeCount;           /* +0x2c */
    byte            reflectionProbes[64];           /* +0x2d */
};                                                  /* sizeof == 0x70 */

struct DiskGfxCell_Version14
{
    vec3_t          mins;                           /* +0x00 */
    vec3_t          maxs;                           /* +0x0c */
    int             aabbTreeIndex;                  /* +0x18 */
    int             firstPortal;                    /* +0x1c */
    int             portalCount;                    /* +0x20 */
    int             firstCullGroup;                 /* +0x24 */
    int             cullGroupCount;                 /* +0x28 */
    int             unused0;                        /* +0x2c */
    int             unused1;                        /* +0x30 */
};                                                  /* sizeof == 0x34 */

struct DiskGfxCullGroup
{
    vec3_t          mins;                           /* +0x00 */
    vec3_t          maxs;                           /* +0x0c */
    int             firstSurface;                   /* +0x18 */
    int             surfaceCount;                   /* +0x1c */
};                                                  /* sizeof == 0x20 */

struct DiskGfxPortal
{
    unsigned int    planeIndex;                     /* +0x00 */
    unsigned int    cellIndex;                      /* +0x04 */
    unsigned int    firstPortalVertex;              /* +0x08 */
    unsigned int    portalVertexCount;              /* +0x0c */
};                                                  /* sizeof == 0x10 */

struct GfxLightGridEntry_Version15
{
    unsigned int    xyzHighBits;                    /* +0x00 */
    byte            xyzLowBitsAndPrimaryVis;        /* +0x04 */
    byte            needsTrace;                     /* +0x05 */
    ushort          colorsIndex;                    /* +0x06 */
};                                                  /* sizeof == 0x08 */


extern unsigned char XModelGetFlags( const XModel *model );     /* 0x0041b2e0 */
extern void          Material_Sort( void );                     /* 0x00461200 */


r_globals_load_t rgl;   /* 0x00656b88 */

static const float s_lightGridRotAxis[3][3] =
{
    {  0.47140452f,  0.0f,         0.33333334f },
    { -0.23570226f,  0.40824828f,  0.33333334f },
    { -0.23570226f, -0.40824828f,  0.33333334f },
};


/* R_FinishStaticVertexBuffer  0x004024b0 */
static void R_FinishStaticVertexBuffer( IDirect3DVertexBuffer9 *vb )
{
}

/* R_ShutdownMaterialUsage  0x004024b0 */
static void R_ShutdownMaterialUsage( void )
{
}

/* R_GetBspMaterial  0x0044cfa0 */
Material *R_GetBspMaterial( unsigned int materialIndex )
{
    const char *name;
    const char *prefix;
    char materialName[256];

    AssertIn( materialIndex, MAX_MAP_MATERIALS );

    name = rgl.load.diskMaterials[materialIndex].material;

    Assert( name[0] );
    Assert( strcmp( name, "noshader" ) );

    if ( !strcmp( name, "$default" ) )
        name = "$default3d";

    if ( name[0] == '*' )
        prefix = "";
    else
        prefix = "wc/";

    Com_sprintf( materialName, sizeof( materialName ), "%s%s", prefix, name );

    return Material_RegisterHandle( materialName, 9 );
}

/* R_UpdateDiskSurfaces_Version14  0x0044d0b0 */
DiskTriangleSoup *R_UpdateDiskSurfaces_Version14( DiskTriangleSoup *oldSurfs, int surfCount )
{
    DiskTriangleSoup *newSurfs;
    int surfIndex;

    newSurfs = ( DiskTriangleSoup * )Hunk_AllocateTempMemory( sizeof( DiskTriangleSoup ) * surfCount );
    memcpy( newSurfs, oldSurfs, sizeof( DiskTriangleSoup ) * surfCount );

    for ( surfIndex = 0; surfIndex < surfCount; surfIndex++ )
    {
        if ( newSurfs[surfIndex].primaryLightIndex == 255 )
            newSurfs[surfIndex].primaryLightIndex = 0;
        else
            newSurfs[surfIndex].primaryLightIndex++;
    }

    return newSurfs;
}

/* R_UpdateDiskSurfaces_Version12  0x0044d100 */
DiskTriangleSoup *R_UpdateDiskSurfaces_Version12( const DiskTriangleSoup_Version12 *oldSurfs, int surfCount )
{
    DiskTriangleSoup *newSurfs;
    int surfIndex;

    newSurfs = ( DiskTriangleSoup * )Hunk_AllocateTempMemory( sizeof( DiskTriangleSoup ) * surfCount );

    for ( surfIndex = 0; surfIndex < surfCount; surfIndex++ )
    {
        newSurfs[surfIndex].materialIndex = oldSurfs[surfIndex].materialIndex;
        newSurfs[surfIndex].lightmapIndex = oldSurfs[surfIndex].lightmapIndex;
        newSurfs[surfIndex].reflectionProbeIndex = oldSurfs[surfIndex].reflectionProbeIndex;
        newSurfs[surfIndex].primaryLightIndex = 1;
        newSurfs[surfIndex].vertexLayerData = oldSurfs[surfIndex].vertexLayerData;
        newSurfs[surfIndex].firstVertex = oldSurfs[surfIndex].firstVertex;
        newSurfs[surfIndex].vertexCount = oldSurfs[surfIndex].vertexCount;
        newSurfs[surfIndex].indexCount = oldSurfs[surfIndex].indexCount;
        newSurfs[surfIndex].firstIndex = oldSurfs[surfIndex].firstIndex;
    }

    return newSurfs;
}

/* R_UpdateDiskSurfaces_Version8  0x0044d180 */
DiskTriangleSoup *R_UpdateDiskSurfaces_Version8( const DiskTriangleSoup_Version8 *oldSurfs, int surfCount )
{
    DiskTriangleSoup *newSurfs;
    int surfIndex;

    newSurfs = ( DiskTriangleSoup * )Hunk_AllocateTempMemory( sizeof( DiskTriangleSoup ) * surfCount );

    for ( surfIndex = 0; surfIndex < surfCount; surfIndex++ )
    {
        newSurfs[surfIndex].materialIndex = oldSurfs[surfIndex].materialIndex;
        newSurfs[surfIndex].lightmapIndex = oldSurfs[surfIndex].lightmapIndex;
        newSurfs[surfIndex].reflectionProbeIndex = oldSurfs[surfIndex].reflectionProbeIndex;
        newSurfs[surfIndex].primaryLightIndex = 1;
        newSurfs[surfIndex].vertexLayerData = 0;
        newSurfs[surfIndex].firstVertex = oldSurfs[surfIndex].firstVertex;
        newSurfs[surfIndex].vertexCount = oldSurfs[surfIndex].vertexCount;
        newSurfs[surfIndex].indexCount = oldSurfs[surfIndex].indexCount;
        newSurfs[surfIndex].firstIndex = oldSurfs[surfIndex].firstIndex;
    }

    return newSurfs;
}

/* R_LoadTriangleSurfaces  0x0044d200 */
void R_LoadTriangleSurfaces( unsigned int bspVersion, TrisType trisType, DiskTriangleSoup **diskSurfaces, unsigned int *surfCount )
{
    if ( bspVersion <= 8 )
    {
        *diskSurfaces = ( DiskTriangleSoup * )Com_GetBspLump( LUMP_TRIANGLES, sizeof( DiskTriangleSoup_Version8 ), surfCount );
        *diskSurfaces = R_UpdateDiskSurfaces_Version8( ( const DiskTriangleSoup_Version8 * )*diskSurfaces, *surfCount );
    }
    else if ( bspVersion <= 12 )
    {
        *diskSurfaces = ( DiskTriangleSoup * )Com_GetBspLump( LUMP_TRIANGLES, sizeof( DiskTriangleSoup_Version12 ), surfCount );
        *diskSurfaces = R_UpdateDiskSurfaces_Version12( ( const DiskTriangleSoup_Version12 * )*diskSurfaces, *surfCount );
    }
    else if ( bspVersion <= 14 )
    {
        *diskSurfaces = ( DiskTriangleSoup * )Com_GetBspLump( LUMP_TRIANGLES, sizeof( DiskTriangleSoup ), surfCount );
        *diskSurfaces = R_UpdateDiskSurfaces_Version14( *diskSurfaces, *surfCount );
    }
    else
    {
        *diskSurfaces = ( DiskTriangleSoup * )Com_GetBspLump( trisType != TRIS_TYPE_LAYERED ? LUMP_UNLAYERED_TRIANGLES : LUMP_TRIANGLES, sizeof( DiskTriangleSoup ), surfCount );
    }
}

static void R_UnloadTriangleSurfaces( unsigned int bspVersion, DiskTriangleSoup *diskSurfaces )
{
    if ( bspVersion <= 14 )
        Hunk_FreeTempMemory( diskSurfaces );
}

/* R_DetermineLightmapCoupling  0x0044d280 */
unsigned int R_DetermineLightmapCoupling( GfxBspLoad *load, int (*coupling)[31] )
{
    DiskTriangleSoup *triSurfs;
    unsigned int triSurfCount;
    unsigned int triSurfIndex;
    unsigned int diskLmapCount;
    unsigned int origLmapCount;
    unsigned int materialIndex;
    unsigned int lmapIndex;
    unsigned int otherLmapIndex;
    int lmapVertCount[31];

    Assert( load );
    Assert( coupling );

    R_LoadTriangleSurfaces( load->bspVersion, load->trisType, &triSurfs, &triSurfCount );

    if ( load->bspVersion >= 7 )
        Com_GetBspLump( LUMP_LIGHTBYTES, 0x300000, &diskLmapCount );
    else
        diskLmapCount = 0;

    origLmapCount = 0;
    for ( triSurfIndex = 0; triSurfIndex < triSurfCount; triSurfIndex++ )
    {
        lmapIndex = triSurfs[triSurfIndex].lightmapIndex;
        if ( lmapIndex != 31 && origLmapCount <= lmapIndex )
            origLmapCount = lmapIndex + 1;
    }

    if ( diskLmapCount && diskLmapCount != origLmapCount )
        Com_Error( ERR_DROP, "LoadMap: funny lump size in %s", s_world.name );

    memset( lmapVertCount, 0, sizeof( lmapVertCount ) );
    memset( coupling, 0, sizeof( int ) * 31 * 31 );

    for ( materialIndex = 0; materialIndex < load->materialCount; materialIndex++ )
    {
        for ( triSurfIndex = 0; triSurfIndex < triSurfCount; triSurfIndex++ )
        {
            if ( triSurfs[triSurfIndex].materialIndex != materialIndex )
                continue;

            lmapIndex = triSurfs[triSurfIndex].lightmapIndex;
            if ( lmapIndex != 31 )
                lmapVertCount[lmapIndex] += triSurfs[triSurfIndex].vertexCount;
        }

        for ( lmapIndex = 0; lmapIndex < origLmapCount; lmapIndex++ )
        {
            if ( !lmapVertCount[lmapIndex] )
                continue;

            for ( otherLmapIndex = lmapIndex + 1; otherLmapIndex < origLmapCount; otherLmapIndex++ )
            {
                if ( !lmapVertCount[otherLmapIndex] )
                    continue;

                coupling[lmapIndex][otherLmapIndex] += lmapVertCount[lmapIndex] + lmapVertCount[otherLmapIndex];
                if ( coupling[lmapIndex][otherLmapIndex] < 0 )
                    coupling[lmapIndex][otherLmapIndex] = 0x7fffffff;
                coupling[otherLmapIndex][lmapIndex] = coupling[lmapIndex][otherLmapIndex];
            }

            lmapVertCount[lmapIndex] = 0;
        }
    }

    if ( triSurfCount )
        R_UnloadTriangleSurfaces( load->bspVersion, triSurfs );

    return origLmapCount;
}

/* R_BuildLightmapMergability  0x0044d480 */
int R_BuildLightmapMergability( GfxBspLoad *load, r_lightmapGroup_t *groupInfo, int *reorder )
{
    int coupling[31][31];
    bool used[31];
    int origLmapCount;
    int newLmapCount;
    int usedCount;
    int wideCount;
    int highCount;
    int mergedCount;
    int lmapIndex;
    int otherLmapIndex;
    int bestLmapIndex;
    int bestOtherLmapIndex;

    origLmapCount = R_DetermineLightmapCoupling( load, coupling );

    memset( used, 0, sizeof( used ) );

    newLmapCount = 0;
    wideCount = 2;
    highCount = 2;

    for ( usedCount = 0; usedCount < origLmapCount; newLmapCount++ )
    {
        while ( wideCount * highCount > origLmapCount - usedCount )
        {
            if ( wideCount < highCount )
                highCount >>= 1;
            else
                wideCount >>= 1;
        }

        if ( wideCount * highCount < 2 )
        {
            for ( lmapIndex = 0; lmapIndex < origLmapCount; lmapIndex++ )
            {
                if ( !used[lmapIndex] )
                {
                    reorder[usedCount++] = lmapIndex;
                    used[lmapIndex] = true;
                    break;
                }
            }
        }
        else
        {
            bestLmapIndex = 31;
            bestOtherLmapIndex = 31;

            for ( lmapIndex = 0; lmapIndex < origLmapCount; lmapIndex++ )
            {
                if ( used[lmapIndex] )
                    continue;

                for ( otherLmapIndex = lmapIndex + 1; otherLmapIndex < origLmapCount; otherLmapIndex++ )
                {
                    if ( used[otherLmapIndex] )
                        continue;

                    if ( bestLmapIndex == 31 || coupling[lmapIndex][otherLmapIndex] > coupling[bestLmapIndex][bestOtherLmapIndex] )
                    {
                        bestLmapIndex = lmapIndex;
                        bestOtherLmapIndex = otherLmapIndex;
                    }
                }
            }

            reorder[usedCount++] = bestOtherLmapIndex;
            reorder[usedCount++] = bestLmapIndex;
            used[bestOtherLmapIndex] = true;
            used[bestLmapIndex] = true;

            for ( mergedCount = 2; mergedCount < wideCount * highCount; mergedCount++ )
            {
                for ( lmapIndex = 0; lmapIndex < origLmapCount; lmapIndex++ )
                {
                    coupling[bestLmapIndex][lmapIndex] += coupling[bestOtherLmapIndex][lmapIndex];
                    coupling[lmapIndex][bestLmapIndex] = coupling[bestLmapIndex][lmapIndex];
                }

                bestOtherLmapIndex = 31;
                for ( otherLmapIndex = 0; otherLmapIndex < origLmapCount; otherLmapIndex++ )
                {
                    if ( used[otherLmapIndex] )
                        continue;

                    if ( bestOtherLmapIndex == 31 || coupling[bestLmapIndex][otherLmapIndex] > coupling[bestLmapIndex][bestOtherLmapIndex] )
                        bestOtherLmapIndex = otherLmapIndex;
                }

                reorder[usedCount++] = bestOtherLmapIndex;
                used[bestOtherLmapIndex] = true;
            }
        }

        groupInfo[newLmapCount].wideCount = wideCount;
        groupInfo[newLmapCount].highCount = highCount;
    }

    Com_Printf( CON_CHANNEL_GFX, "%i merged lightmaps from %i original lightmaps\n", newLmapCount, origLmapCount );

    return origLmapCount;
}

static void R_CopyLightmap( const byte *srcImage, int srcWidth, int srcHeight, int bytesPerPixel, byte *dstImage, int tileX, int tileY, int tilesWide )
{
    int y;

    dstImage += bytesPerPixel * ( srcWidth * tilesWide * srcHeight * tileY + srcWidth * tileX );

    for ( y = 0; y < srcHeight; y++ )
    {
        Com_Memcpy( dstImage, srcImage, bytesPerPixel * srcWidth );
        srcImage += bytesPerPixel * srcWidth;
        dstImage += tilesWide * bytesPerPixel * srcWidth;
    }
}

/* R_LoadLightmaps  0x0044d6f0 */
void R_LoadLightmaps( GfxBspLoad *load )
{
    r_lightmapGroup_t groupInfo[31];
    int reorder[31];
    int oldLmapCount;
    int oldLmapBaseIndex;
    int oldLmapIndex;
    int groupCount;
    int tileIndex;
    int totalImageSize;
    int x;
    int y;
    byte newLmapIndex;
    byte *primaryImage;
    byte *secondaryImage;
    const byte *buf;
    const byte *buf_p;
    unsigned int len;
    LightDefCopyConfig defCopyCfg;

    Assert( load );

    load->lmapMergeInfo[31].index = 31;
    load->lmapMergeInfo[31].shift[0] = 0.0f;
    load->lmapMergeInfo[31].shift[1] = 0.0f;
    load->lmapMergeInfo[31].scale[0] = 1.0f;
    load->lmapMergeInfo[31].scale[1] = 1.0f;

    oldLmapCount = R_BuildLightmapMergability( load, groupInfo, reorder );
    if ( !oldLmapCount )
    {
        s_world.lightmapCount = 0;
        return;
    }

    totalImageSize = groupInfo[0].wideCount * groupInfo[0].highCount * 0x300000;
    primaryImage = ( byte * )Hunk_AllocateTempMemory( totalImageSize );
    secondaryImage = &primaryImage[groupInfo[0].wideCount * groupInfo[0].highCount * 0x100000];

    buf = ( const byte * )Com_GetBspLump( LUMP_LIGHTBYTES, 1, &len );
    if ( load->bspVersion < 7 )
        len = 0;

    if ( !len )
        memset( primaryImage, 0xff, totalImageSize );

    s_world.lightmaps = ( GfxLightmapArray * )Hunk_Alloc( sizeof( GfxLightmapArray ) * 32 );

    newLmapIndex = 0;
    for ( oldLmapBaseIndex = 0; oldLmapBaseIndex < oldLmapCount; oldLmapBaseIndex += groupCount )
    {
        Assert( newLmapIndex == 0 || groupInfo[newLmapIndex].wideCount <= groupInfo[newLmapIndex - 1].wideCount );
        Assert( newLmapIndex == 0 || groupInfo[newLmapIndex].highCount <= groupInfo[newLmapIndex - 1].highCount );

        groupCount = groupInfo[newLmapIndex].wideCount * groupInfo[newLmapIndex].highCount;

        for ( tileIndex = 0; tileIndex < groupCount; tileIndex++ )
        {
            oldLmapIndex = reorder[oldLmapBaseIndex + tileIndex];
            x = tileIndex % groupInfo[newLmapIndex].wideCount;
            y = tileIndex / groupInfo[newLmapIndex].wideCount;

            if ( len )
            {
                buf_p = &buf[0x300000 * oldLmapIndex];
                R_CopyLightmap( buf_p, 512, 512, 4, secondaryImage, x, y, groupInfo[newLmapIndex].wideCount );
                buf_p += 0x100000;
                R_CopyLightmap( buf_p, 512, 512, 4, secondaryImage, x, groupInfo[newLmapIndex].highCount + y, groupInfo[newLmapIndex].wideCount );
                buf_p += 0x100000;
                R_CopyLightmap( buf_p, 1024, 1024, 1, primaryImage, x, y, groupInfo[newLmapIndex].wideCount );
            }

            load->lmapMergeInfo[oldLmapIndex].index = newLmapIndex;
            load->lmapMergeInfo[oldLmapIndex].scale[0] = 1.0f / groupInfo[newLmapIndex].wideCount;
            load->lmapMergeInfo[oldLmapIndex].scale[1] = 1.0f / groupInfo[newLmapIndex].highCount;
            load->lmapMergeInfo[oldLmapIndex].shift[0] = x * load->lmapMergeInfo[oldLmapIndex].scale[0];
            load->lmapMergeInfo[oldLmapIndex].shift[1] = y * load->lmapMergeInfo[oldLmapIndex].scale[1];
        }

        defCopyCfg.dest = secondaryImage;
        defCopyCfg.zoom = groupInfo[newLmapIndex].wideCount;
        R_EnumLightDefs( R_CopyLightDefAttenuationImage, &defCopyCfg );

        s_world.lightmaps[newLmapIndex].primary = Image_Alloc( va( "*lightmap%i_primary", newLmapIndex ), IMG_CATEGORY_LIGHTMAP, TS_FUNCTION, 4 );
        SanityCheck( s_world.lightmaps[newLmapIndex].primary );
        Image_Generate2D( s_world.lightmaps[newLmapIndex].primary, primaryImage,
                          groupInfo[newLmapIndex].wideCount << 10, groupInfo[newLmapIndex].highCount << 10, D3DFMT_L8 );

        s_world.lightmaps[newLmapIndex].secondary = Image_Alloc( va( "*lightmap%i_secondary", newLmapIndex ), IMG_CATEGORY_LIGHTMAP, TS_FUNCTION, 4 );
        SanityCheck( s_world.lightmaps[newLmapIndex].secondary );
        Image_Generate2D( s_world.lightmaps[newLmapIndex].secondary, secondaryImage,
                          groupInfo[newLmapIndex].wideCount << 9, groupInfo[newLmapIndex].highCount << 10, D3DFMT_A8R8G8B8 );

        newLmapIndex++;
    }

    s_world.lightmapCount = newLmapIndex;

    Hunk_FreeTempMemory( primaryImage );

    Assertx( (s_world.lightmapCount <= ((93 * 1024 * 1024) / ((1024 * 1024 * 1 * 1) + (512 * 512 * 4 * 2)))), "(s_world.lightmapCount) = %i", s_world.lightmapCount );

    s_world.lightmapPrimaryTextures = ( GfxTexture * )Hunk_Alloc( sizeof( GfxTexture ) * s_world.lightmapCount );
    s_world.lightmapSecondaryTextures = ( GfxTexture * )Hunk_Alloc( sizeof( GfxTexture ) * s_world.lightmapCount );
}

/* R_ModernizeLegacyLightGridColors  0x0044dbb0 */
void R_ModernizeLegacyLightGridColors( const unsigned char *legacyColors, GfxLightGridColors *modernColors )
{
    int x;
    int y;
    int z;
    int basisIndex;
    int channelIndex;
    int cornerIndex;
    vec3_t delta;
    vec3_t rotated;
    vec3_t projected;
    float length;
    float axisWeight[2][3];
    float cornerWeight[8];
    float colorSum;

    basisIndex = 0;

    for ( z = 0; z < 4; z++ )
    {
        delta[2] = z * ( 2.0f / 3.0f ) - 1.0f;

        for ( y = 0; y < 4; y++ )
        {
            delta[1] = y * ( 2.0f / 3.0f ) - 1.0f;

            for ( x = 0; x < 4; x++ )
            {
                if ( x > 0 && x < 3 && y > 0 && y < 3 && z > 0 && z < 3 )
                    continue;

                delta[0] = x * ( 2.0f / 3.0f ) - 1.0f;

                rotated[0] = Vec3Dot( delta, s_lightGridRotAxis[0] );
                rotated[1] = Vec3Dot( delta, s_lightGridRotAxis[1] );
                rotated[2] = Vec3Dot( delta, s_lightGridRotAxis[2] );

                length = I_fmax( I_fabs( rotated[0] ), I_fmax( I_fabs( rotated[1] ), I_fabs( rotated[2] ) ) );
                SanityCheck( length > 0.0f );

                Vec3Scale( rotated, 1.0f / length, projected );

                axisWeight[0][0] = projected[0] * 0.5f + 0.5f;
                axisWeight[1][0] = 1.0f - axisWeight[0][0];
                axisWeight[0][1] = projected[1] * 0.5f + 0.5f;
                axisWeight[1][1] = 1.0f - axisWeight[0][1];
                axisWeight[0][2] = projected[2] * 0.5f + 0.5f;
                axisWeight[1][2] = 1.0f - axisWeight[0][2];

                cornerWeight[0] = axisWeight[0][0] * axisWeight[0][1] * axisWeight[0][2];
                cornerWeight[1] = axisWeight[1][0] * axisWeight[0][1] * axisWeight[0][2];
                cornerWeight[2] = axisWeight[0][0] * axisWeight[1][1] * axisWeight[0][2];
                cornerWeight[3] = axisWeight[1][0] * axisWeight[1][1] * axisWeight[0][2];
                cornerWeight[4] = axisWeight[0][0] * axisWeight[0][1] * axisWeight[1][2];
                cornerWeight[5] = axisWeight[1][0] * axisWeight[0][1] * axisWeight[1][2];
                cornerWeight[6] = axisWeight[0][0] * axisWeight[1][1] * axisWeight[1][2];
                cornerWeight[7] = axisWeight[1][0] * axisWeight[1][1] * axisWeight[1][2];

                Assert( I_fabs( cornerWeight[0] + cornerWeight[1] + cornerWeight[2] + cornerWeight[3] + cornerWeight[4] + cornerWeight[5] + cornerWeight[6] + cornerWeight[7] - 1.0f ) < 0.001f );

                for ( channelIndex = 0; channelIndex < 3; channelIndex++ )
                {
                    colorSum = 0.0f;
                    for ( cornerIndex = 0; cornerIndex < 8; cornerIndex++ )
                        colorSum += legacyColors[channelIndex * 8 + cornerIndex] * cornerWeight[cornerIndex];
                    modernColors->rgb[basisIndex][channelIndex] = ( byte )colorSum;
                }

                basisIndex++;
            }
        }
    }

    SanityCheck( basisIndex == GFX_LIGHTGRID_SAMPLE_COUNT );
}

/* R_LoadDefaultLightGridColors  0x0044dfd0 */
void R_LoadDefaultLightGridColors( GfxLightGridColors *colors )
{
    int x;
    int y;
    int z;
    int basisIndex;
    vec3_t delta;
    vec3_t rotated;
    vec3_t projected;
    float length;

    basisIndex = 0;

    for ( z = 0; z < 4; z++ )
    {
        delta[2] = z * ( 2.0f / 3.0f ) - 1.0f;

        for ( y = 0; y < 4; y++ )
        {
            delta[1] = y * ( 2.0f / 3.0f ) - 1.0f;

            for ( x = 0; x < 4; x++ )
            {
                if ( x > 0 && x < 3 && y > 0 && y < 3 && z > 0 && z < 3 )
                    continue;

                delta[0] = x * ( 2.0f / 3.0f ) - 1.0f;

                rotated[0] = Vec3Dot( delta, s_lightGridRotAxis[0] );
                rotated[1] = Vec3Dot( delta, s_lightGridRotAxis[1] );
                rotated[2] = Vec3Dot( delta, s_lightGridRotAxis[2] );

                length = I_fmax( I_fabs( rotated[0] ), I_fmax( I_fabs( rotated[1] ), I_fabs( rotated[2] ) ) );
                SanityCheck( length > 0.0f );

                Vec3Scale( rotated, 1.0f / length, projected );

                colors->rgb[basisIndex][0] = ( byte )( ( projected[0] * 0.5f + 0.5f ) * 255.0f );
                colors->rgb[basisIndex][1] = ( byte )( ( projected[1] * 0.5f + 0.5f ) * 255.0f );
                colors->rgb[basisIndex][2] = ( byte )( ( projected[2] * 0.5f + 0.5f ) * 255.0f );

                basisIndex++;
            }
        }
    }

    SanityCheck( basisIndex == GFX_LIGHTGRID_SAMPLE_COUNT );
}

/* R_InitEmptyLightGrid  0x0044e260 */
void R_InitEmptyLightGrid()
{
    s_world.lightGrid.mins[0] = 0;
    s_world.lightGrid.mins[1] = 0;
    s_world.lightGrid.mins[2] = 0;
    s_world.lightGrid.maxs[0] = 0;
    s_world.lightGrid.maxs[1] = 0;
    s_world.lightGrid.maxs[2] = 0;
    s_world.lightGrid.rowAxis = 0;
    s_world.lightGrid.colAxis = 1;
    s_world.lightGrid.rowDataStart = ( unsigned short * )Hunk_Alloc( sizeof( unsigned short ) );
    s_world.lightGrid.rowDataStart[0] = 0xFFFF;
}

/* R_AnnotatedLightGridPointSortsBefore  0x0044e2b0 */
bool R_AnnotatedLightGridPointSortsBefore( const AnnotatedLightGridPoint &p0, const AnnotatedLightGridPoint &p1 )
{
    if ( p0.pos[s_world.lightGrid.rowAxis] < p1.pos[s_world.lightGrid.rowAxis] )
        return true;
    if ( p0.pos[s_world.lightGrid.rowAxis] > p1.pos[s_world.lightGrid.rowAxis] )
        return false;

    if ( p0.pos[s_world.lightGrid.colAxis] < p1.pos[s_world.lightGrid.colAxis] )
        return true;
    if ( p0.pos[s_world.lightGrid.colAxis] > p1.pos[s_world.lightGrid.colAxis] )
        return false;

    return p0.pos[2] < p1.pos[2];
}

/* R_EmitEmptyLightGridBlock_Version15  0x0044e300 */
void R_EmitEmptyLightGridBlock_Version15( unsigned int emptyCount )
{
    while ( emptyCount > 255 )
    {
        Assert( s_world.lightGrid.rawRowDataSize + 2 < MAX_MAP_LIGHTGRID_POINTS * 3 );
        s_world.lightGrid.rawRowData[s_world.lightGrid.rawRowDataSize + 0] = 255;
        s_world.lightGrid.rawRowData[s_world.lightGrid.rawRowDataSize + 1] = 0;
        s_world.lightGrid.rawRowDataSize += 2;
        emptyCount -= 255;
    }

    Assert( s_world.lightGrid.rawRowDataSize + 2 < MAX_MAP_LIGHTGRID_POINTS * 3 );
    s_world.lightGrid.rawRowData[s_world.lightGrid.rawRowDataSize + 0] = emptyCount;
    s_world.lightGrid.rawRowData[s_world.lightGrid.rawRowDataSize + 1] = 0;
    s_world.lightGrid.rawRowDataSize += 2;
}

static void R_EmitLightGridEntry_Version15( const AnnotatedLightGridPoint *point )
{
    s_world.lightGrid.entries[s_world.lightGrid.entryCount] = point->entry;
    s_world.lightGrid.entryCount++;
}

static void R_EmitDefaultLightGridEntry_Version15()
{
    s_world.lightGrid.entries[s_world.lightGrid.entryCount].colorsIndex = 0;
    s_world.lightGrid.entries[s_world.lightGrid.entryCount].primaryLightIndex = s_world.lightGrid.sunPrimaryLightIndex;
    s_world.lightGrid.entries[s_world.lightGrid.entryCount].needsTrace = 0;
    s_world.lightGrid.entryCount++;
}

/* R_EmitLightGridBlock_Version15  0x0044e3e0 */
bool R_EmitLightGridBlock_Version15( const AnnotatedLightGridPoint *pointsArray, unsigned int runCount, const unsigned short *zSubRange, const unsigned short *zRangeGlobal, unsigned int beginBlock, unsigned int endBlock )
{
    unsigned int height;
    unsigned int pointIndex;
    unsigned int colOffset;
    unsigned int zOffset;
    unsigned short zBase;
    bool zBaseUsesShort;
    int runLength;

    height = zSubRange[1] - zSubRange[0] + 1;
    if ( height > 255 )
    {
        Com_PrintWarning( CON_CHANNEL_GFX, "light grid vertical variation is too extreme -- ignoring light grid" );
        return false;
    }

    AssertCmp( runCount * height, >=, endBlock - beginBlock );

    pointIndex = beginBlock;
    for ( colOffset = 0; colOffset < runCount; colOffset++ )
    {
        for ( zOffset = 0; zOffset < height; zOffset++ )
        {
            if ( pointsArray[pointIndex].pos[2] == pointsArray[beginBlock].pos[2] + zOffset )
            {
                Assert( pointsArray[pointIndex].pos[s_world.lightGrid.colAxis] == pointsArray[beginBlock].pos[s_world.lightGrid.colAxis] + colOffset );
                R_EmitLightGridEntry_Version15( &pointsArray[pointIndex] );
                pointIndex++;
            }
            else
            {
                R_EmitDefaultLightGridEntry_Version15();
            }
        }
    }

    Assert( pointIndex == endBlock );

    zBase = zSubRange[0] - zRangeGlobal[0];
    zBaseUsesShort = zRangeGlobal[1] - zRangeGlobal[0] + 1 > 255;

    do
    {
        runLength = runCount;
        if ( runLength > 255 )
            runLength = 255;

        Assert( s_world.lightGrid.rawRowDataSize + 4 < MAX_MAP_LIGHTGRID_ROWDATA );
        s_world.lightGrid.rawRowData[s_world.lightGrid.rawRowDataSize + 0] = runLength;
        s_world.lightGrid.rawRowData[s_world.lightGrid.rawRowDataSize + 1] = height;
        s_world.lightGrid.rawRowData[s_world.lightGrid.rawRowDataSize + 2] = zBase;
        s_world.lightGrid.rawRowDataSize += 3;

        if ( zBaseUsesShort )
        {
            s_world.lightGrid.rawRowData[s_world.lightGrid.rawRowDataSize] = zBase >> 8;
            s_world.lightGrid.rawRowDataSize++;
        }

        runCount -= runLength;
    }
    while ( runCount );

    return true;
}

/* R_CompressLightGridRow_Version15  0x0044e650 */
bool R_CompressLightGridRow_Version15( const AnnotatedLightGridPoint *pointsArray, unsigned int beginRow, unsigned int endRow, const unsigned short *zRangeGlobal )
{
    GfxLightGridRow rowHeader;
    unsigned int beginCol;
    unsigned int endCol;
    unsigned int beginBlock;
    unsigned short col;
    unsigned short colRun;
    unsigned short run;
    unsigned short zSubRange[2];
    unsigned short zSubRangeRun[2];

    rowHeader.colStart = pointsArray[beginRow].pos[s_world.lightGrid.colAxis];
    rowHeader.colCount = pointsArray[endRow - 1].pos[s_world.lightGrid.colAxis] - rowHeader.colStart + 1;
    rowHeader.zStart = zRangeGlobal[0];
    rowHeader.zCount = zRangeGlobal[1] - rowHeader.zStart + 1;
    rowHeader.firstEntry = s_world.lightGrid.entryCount;

    *( GfxLightGridRow * )&s_world.lightGrid.rawRowData[s_world.lightGrid.rawRowDataSize] = rowHeader;
    s_world.lightGrid.rawRowDataSize += sizeof( GfxLightGridRow );

    beginBlock = 0;
    zSubRangeRun[0] = 0xFFFF;
    zSubRangeRun[1] = 0;
    colRun = 0xFFFF;
    run = 0;

    for ( beginCol = beginRow; beginCol != endRow; beginCol = endCol )
    {
        col = pointsArray[beginCol].pos[s_world.lightGrid.colAxis];
        for ( endCol = beginCol + 1; endCol != endRow; endCol++ )
        {
            if ( pointsArray[endCol].pos[s_world.lightGrid.colAxis] != col )
                break;
        }

        zSubRange[0] = pointsArray[beginCol].pos[2];
        zSubRange[1] = pointsArray[endCol - 1].pos[2];

        if ( col == colRun + run && zSubRange[0] == zSubRangeRun[0] && zSubRange[1] == zSubRangeRun[1] && run < 255 )
        {
            run++;
            continue;
        }

        if ( run )
        {
            if ( !R_EmitLightGridBlock_Version15( pointsArray, run, zSubRangeRun, zRangeGlobal, beginBlock, beginCol ) )
                return false;

            if ( col != colRun + run )
                R_EmitEmptyLightGridBlock_Version15( col - colRun - run );
        }

        beginBlock = beginCol;
        zSubRangeRun[0] = zSubRange[0];
        zSubRangeRun[1] = zSubRange[1];
        colRun = col;
        run = 1;
    }

    if ( !R_EmitLightGridBlock_Version15( pointsArray, run, zSubRangeRun, zRangeGlobal, beginBlock, endRow ) )
        return false;

    s_world.lightGrid.rawRowDataSize = ( s_world.lightGrid.rawRowDataSize + 3 ) & ~3;

    return true;
}

/* R_EncodeLightGrid_Version15  0x0044e820 */
bool R_EncodeLightGrid_Version15( const AnnotatedLightGridPoint *pointsArray, unsigned int pointsArrayCount )
{
    const AnnotatedLightGridPoint *point;
    unsigned int pointIndex;
    unsigned int pointCount;
    unsigned short row;
    unsigned short rowIndex;
    unsigned short zRange[2];

    Assert( s_world.lightGrid.entryCount == 0 );

    for ( pointIndex = 0; pointIndex < pointsArrayCount; pointIndex += pointCount )
    {
        point = &pointsArray[pointIndex];
        row = point->pos[s_world.lightGrid.rowAxis];
        zRange[0] = point->pos[2];
        zRange[1] = point->pos[2];

        for ( pointCount = 1; pointIndex + pointCount < pointsArrayCount; pointCount++ )
        {
            point = &pointsArray[pointIndex + pointCount];
            if ( point->pos[s_world.lightGrid.rowAxis] != row )
                break;

            if ( zRange[0] > point->pos[2] )
                zRange[0] = point->pos[2];
            if ( zRange[1] < point->pos[2] )
                zRange[1] = point->pos[2];
        }

        rowIndex = row - s_world.lightGrid.mins[s_world.lightGrid.rowAxis];
        s_world.lightGrid.rowDataStart[rowIndex] = s_world.lightGrid.rawRowDataSize >> 2;
        SanityCheckCmp( static_cast< uint >( s_world.lightGrid.rowDataStart[rowIndex] * 4 ), ==, s_world.lightGrid.rawRowDataSize );

        if ( !R_CompressLightGridRow_Version15( pointsArray, pointIndex, pointIndex + pointCount, zRange ) )
            return false;

        Assert( s_world.lightGrid.rowDataStart[rowIndex] != s_world.lightGrid.rawRowDataSize );
    }

    AssertCmp( s_world.lightGrid.entryCount, >=, pointsArrayCount );

    return true;
}

/* R_AssertLightGridValid  0x0044e9c0 */
void R_AssertLightGridValid( const GfxLightGrid *lightGrid )
{
    unsigned int rowCount;
    unsigned int rowIndex;
    const GfxLightGridRow *row;

    AssertCmp( lightGrid->mins[0], <=, lightGrid->maxs[0] );
    AssertCmp( lightGrid->mins[1], <=, lightGrid->maxs[1] );
    AssertCmp( lightGrid->mins[2], <=, lightGrid->maxs[2] );

    rowCount = lightGrid->maxs[lightGrid->rowAxis] - lightGrid->mins[lightGrid->rowAxis] + 1;
    AssertCmp( rowCount, <=, WORLD_SIZE >> GFX_LIGHTGRID_BITS_XY );

    for ( rowIndex = 0; rowIndex < rowCount; rowIndex++ )
    {
        if ( lightGrid->rowDataStart[rowIndex] == 0xFFFF )
            continue;

        AssertIn( lightGrid->rowDataStart[rowIndex] * 4, lightGrid->rawRowDataSize );
        row = ( const GfxLightGridRow * )&lightGrid->rawRowData[lightGrid->rowDataStart[rowIndex] * 4];
        AssertIn( row->firstEntry, lightGrid->entryCount );
    }
}

/* R_LoadLightGridHeader  0x0044eb10 */
void R_LoadLightGridHeader()
{
    const DiskLightGridHeader *header;
    unsigned int len;
    unsigned int rowCount;

    header = ( const DiskLightGridHeader * )Com_GetBspLump( LUMP_LIGHTGRIDHEADER, 1, &len );
    if ( len < 20 )
        Com_Error( ERR_DROP, "light grid header is truncated" );

    rowCount = header->maxs[header->rowAxis] - header->mins[header->rowAxis] + 1;
    if ( len != sizeof( unsigned short ) * rowCount + 20 )
        Com_Error( ERR_DROP, "light grid header has unexpected size" );

    s_world.lightGrid.sunPrimaryLightIndex = s_world.sunPrimaryLightIndex;
    s_world.lightGrid.mins[0] = header->mins[0];
    s_world.lightGrid.mins[1] = header->mins[1];
    s_world.lightGrid.mins[2] = header->mins[2];
    s_world.lightGrid.maxs[0] = header->maxs[0];
    s_world.lightGrid.maxs[1] = header->maxs[1];
    s_world.lightGrid.maxs[2] = header->maxs[2];
    s_world.lightGrid.rowAxis = header->rowAxis;
    s_world.lightGrid.colAxis = header->colAxis;
    s_world.lightGrid.rowDataStart = ( unsigned short * )Hunk_Alloc( sizeof( unsigned short ) * rowCount );
    Com_Memcpy( s_world.lightGrid.rowDataStart, header->rowDataStart, sizeof( unsigned short ) * rowCount );

    if ( !s_world.lightGrid.entryCount )
        R_InitEmptyLightGrid();
    else
        R_AssertLightGridValid( &s_world.lightGrid );
}

/* R_LoadLightGridColors  0x0044ec00 */
void R_LoadLightGridColors( unsigned int bspVersion )
{
    const byte *rawColorData;
    unsigned int colorIndex;

    rawColorData = ( const byte * )Com_GetBspLump( LUMP_LIGHTGRIDCOLORS, bspVersion > 10 ? sizeof( GfxLightGridColors ) : 24, &s_world.lightGrid.colorCount );
    s_world.lightGrid.colors = ( GfxLightGridColors * )Hunk_Alloc( sizeof( GfxLightGridColors ) * ( s_world.lightGrid.colorCount + 1 ) );

    if ( bspVersion <= 10 )
    {
        for ( colorIndex = 0; colorIndex < s_world.lightGrid.colorCount; colorIndex++ )
            R_ModernizeLegacyLightGridColors( &rawColorData[24 * colorIndex], &s_world.lightGrid.colors[colorIndex] );
    }
    else
    {
        Com_Memcpy( s_world.lightGrid.colors, rawColorData, sizeof( GfxLightGridColors ) * s_world.lightGrid.colorCount );
    }

    R_LoadDefaultLightGridColors( &s_world.lightGrid.colors[s_world.lightGrid.colorCount] );
    s_world.lightGrid.colorCount++;
}

/* R_LoadLightGridEntries  0x0044ecc0 */
void R_LoadLightGridEntries()
{
    const GfxLightGridEntry *in;
    GfxLightGridEntry *out;
    unsigned int entryIndex;

    in = ( const GfxLightGridEntry * )Com_GetBspLump( LUMP_LIGHTGRIDENTRIES, sizeof( GfxLightGridEntry ), &s_world.lightGrid.entryCount );
    out = ( GfxLightGridEntry * )Hunk_Alloc( sizeof( GfxLightGridEntry ) * s_world.lightGrid.entryCount );
    s_world.lightGrid.entries = out;

    for ( entryIndex = 0; entryIndex < s_world.lightGrid.entryCount; entryIndex++ )
    {
        out->colorsIndex = in->colorsIndex;
        out->primaryLightIndex = in->primaryLightIndex;
        out->needsTrace = in->needsTrace;
        in++;
        out++;
    }
}

/* R_CreateDefaultProbe  0x0044ed20 */
void R_CreateDefaultProbe()
{
    DiskGfxReflectionProbe probeRawData;
    unsigned int pixelIndex;

    probeRawData.origin[0] = 0.0f;
    probeRawData.origin[1] = 0.0f;
    probeRawData.origin[2] = 0.0f;
    memset( probeRawData.colorCorrectionFilename, 0, sizeof( probeRawData.colorCorrectionFilename ) );

    for ( pixelIndex = 0; pixelIndex < sizeof( probeRawData.pixels ); pixelIndex += 4 )
        *( unsigned int * )&probeRawData.pixels[pixelIndex] = 0xFFFF0000;

    R_GenerateReflectionImages( s_world.reflectionProbes, &probeRawData, 1, 0 );
}

/* R_LoadReflectionProbes  0x0044eda0 */
void R_LoadReflectionProbes( unsigned int bspVersion )
{
    const DiskGfxReflectionProbe *reflectionProbeRawData;
    const DiskGfxReflectionProbe11 *reflectionProbeRawData11;
    DiskGfxReflectionProbe *reflectionProbeRawData12;
    unsigned int probeIndex;

    if ( bspVersion <= 11 )
    {
        reflectionProbeRawData11 = ( const DiskGfxReflectionProbe11 * )Com_GetBspLump( LUMP_REFLECTION_PROBES, sizeof( DiskGfxReflectionProbe11 ), &s_world.reflectionProbeCount );
        s_world.reflectionProbeCount++;
        s_world.reflectionProbes = ( GfxReflectionProbe * )Hunk_Alloc( sizeof( GfxReflectionProbe ) * s_world.reflectionProbeCount );
        s_world.reflectionProbeTextures = ( GfxTexture * )Hunk_Alloc( sizeof( GfxTexture ) * s_world.reflectionProbeCount );

        reflectionProbeRawData12 = ( DiskGfxReflectionProbe * )Hunk_AllocateTempMemory( sizeof( DiskGfxReflectionProbe ) * s_world.reflectionProbeCount );
        for ( probeIndex = 0; probeIndex < s_world.reflectionProbeCount - 1; probeIndex++ )
        {
            memset( reflectionProbeRawData12[probeIndex].colorCorrectionFilename, 0, sizeof( reflectionProbeRawData12[probeIndex].colorCorrectionFilename ) );
            Vec3Copy( reflectionProbeRawData11[probeIndex].origin, reflectionProbeRawData12[probeIndex].origin );
            memcpy( reflectionProbeRawData12[probeIndex].pixels, reflectionProbeRawData11[probeIndex].pixels, sizeof( reflectionProbeRawData12[probeIndex].pixels ) );
        }

        R_CreateDefaultProbe();
        R_GenerateReflectionImages( s_world.reflectionProbes + 1, reflectionProbeRawData12, s_world.reflectionProbeCount - 1, 1 );
        Hunk_FreeTempMemory( reflectionProbeRawData12 );
    }
    else
    {
        reflectionProbeRawData = ( const DiskGfxReflectionProbe * )Com_GetBspLump( LUMP_REFLECTION_PROBES, sizeof( DiskGfxReflectionProbe ), &s_world.reflectionProbeCount );
        s_world.reflectionProbeCount++;
        s_world.reflectionProbes = ( GfxReflectionProbe * )Hunk_Alloc( sizeof( GfxReflectionProbe ) * s_world.reflectionProbeCount );
        s_world.reflectionProbeTextures = ( GfxTexture * )Hunk_Alloc( sizeof( GfxTexture ) * s_world.reflectionProbeCount );

        R_CreateDefaultProbe();
        R_GenerateReflectionImages( s_world.reflectionProbes + 1, reflectionProbeRawData, s_world.reflectionProbeCount - 1, 1 );
    }

    rgl.reflectionProbesLoaded = 1;
}

/* R_SurfCalculateMagicPortalVerts  0x0044ef20 */
void R_SurfCalculateMagicPortalVerts( GfxSurface *surface, GfxWorldVertex *vertsMem )
{
    unsigned int triFillId[1024];
    vec3_t centerAccum[1024];
    float centerWeight[1024];
    unsigned int triCount;
    unsigned int triIndex;
    unsigned int otherTriIndex;
    unsigned int fillId;
    int vertIndex[3];
    int otherVertIndex[3];
    int vertIter;
    int otherVertIter;
    int vert;
    bool done;

    triCount = surface->tris.triCount;

    Assert( triCount <= ARRAY_COUNT( triFillId ) );
    Assert( triCount <= ARRAY_COUNT( centerAccum ) );
    Assert( triCount <= ARRAY_COUNT( centerWeight ) );

    for ( triIndex = 0; triIndex < triCount; triIndex++ )
    {
        triFillId[triIndex] = triIndex;
        Vec3Clear( centerAccum[triIndex] );
        centerWeight[triIndex] = 0.0f;
    }

    do
    {
        done = true;

        for ( triIndex = 0; triIndex < triCount; triIndex++ )
        {
            for ( vertIter = 0; vertIter < 3; vertIter++ )
                vertIndex[vertIter] = surface->tris.firstVertex + s_world.indices[surface->tris.baseIndex + triIndex * 3 + vertIter];

            for ( otherTriIndex = 0; otherTriIndex < triCount; otherTriIndex++ )
            {
                for ( vertIter = 0; vertIter < 3; vertIter++ )
                    otherVertIndex[vertIter] = surface->tris.firstVertex + s_world.indices[surface->tris.baseIndex + otherTriIndex * 3 + vertIter];

                for ( vertIter = 0; vertIter < 3; vertIter++ )
                {
                    for ( otherVertIter = 0; otherVertIter < 3; otherVertIter++ )
                    {
                        if ( vertIndex[vertIter] != otherVertIndex[otherVertIter] )
                            continue;

                        if ( triFillId[triIndex] == triFillId[otherTriIndex] )
                            continue;

                        if ( triFillId[triIndex] < triFillId[otherTriIndex] )
                            triFillId[otherTriIndex] = triFillId[triIndex];
                        else
                            triFillId[triIndex] = triFillId[otherTriIndex];

                        done = false;
                    }
                }
            }
        }
    }
    while ( !done );

    for ( triIndex = 0; triIndex < triCount; triIndex++ )
    {
        fillId = triFillId[triIndex];
        for ( vertIter = 0; vertIter < 3; vertIter++ )
        {
            vert = surface->tris.firstVertex + s_world.indices[surface->tris.baseIndex + triIndex * 3 + vertIter];
            Vec3Add( centerAccum[fillId], vertsMem[vert].xyz, centerAccum[fillId] );
            centerWeight[fillId] += 1.0f;
        }
    }

    for ( triIndex = 0; triIndex < triCount; triIndex++ )
    {
        if ( centerWeight[triIndex] > 0.0f )
            Vec3Scale( centerAccum[triIndex], 1.0f / centerWeight[triIndex], centerAccum[triIndex] );
    }

    for ( triIndex = 0; triIndex < triCount; triIndex++ )
    {
        fillId = triFillId[triIndex];
        for ( vertIter = 0; vertIter < 3; vertIter++ )
        {
            vert = surface->tris.firstVertex + s_world.indices[surface->tris.baseIndex + triIndex * 3 + vertIter];
            vertsMem[vert].texCoord[0] = centerAccum[fillId][0];
            vertsMem[vert].texCoord[1] = centerAccum[fillId][1];
            vertsMem[vert].lmapCoord[0] = centerAccum[fillId][2];
            vertsMem[vert].lmapCoord[1] = 1.0f;
        }
    }
}

/* R_FinalizeSurfVerts  0x0044f320 */
void R_FinalizeSurfVerts( const Material *material, GfxSurface *surface, const DiskGfxVertex *vertsDisk, const r_lightmapMerge_t *merge, GfxWorldVertex *vertsMem, unsigned int vertCount )
{
    unsigned int indexCount;
    unsigned int indexIndex;
    unsigned int vertIndex;

    Assert( material );
    Assert( surface );
    Assert( vertsDisk );
    Assert( merge );
    Assert( vertsMem );

    ClearBounds( surface->bounds[0], surface->bounds[1] );

    indexCount = 3 * surface->tris.triCount;
    AssertIn( surface->tris.baseIndex + indexCount - 1, s_world.indexCount );

    for ( indexIndex = 0; indexIndex < indexCount; indexIndex++ )
    {
        vertIndex = surface->tris.firstVertex + s_world.indices[surface->tris.baseIndex + indexIndex];
        AssertIn( vertIndex, vertCount );

        AddPointToBounds( vertsMem[vertIndex].xyz, surface->bounds[0], surface->bounds[1] );

        vertsMem[vertIndex].lmapCoord[0] = vertsDisk[vertIndex].lmapCoord[0] * merge->scale[0] + merge->shift[0];
        vertsMem[vertIndex].lmapCoord[1] = vertsDisk[vertIndex].lmapCoord[1] * merge->scale[1] + merge->shift[1];
    }

    if ( material->info.gameFlags & 0x20 )
        R_SurfCalculateMagicPortalVerts( surface, vertsMem );
}

/* R_CalculateOutdoorBounds  0x0044f4e0 */
void R_CalculateOutdoorBounds( GfxBspLoad *load, const DiskTriangleSoup *diskSurfaces )
{
    int surfCount;
    int surfIndex;

    ClearBounds( load->outdoorMins, load->outdoorMaxs );

    Assert( s_world.modelCount > 0 );
    Assertx( (s_world.models[0].startSurfIndex == 0), "(s_world.models[0].startSurfIndex) = %i", s_world.models[0].startSurfIndex );

    surfCount = s_world.models[0].surfaceCount;

    for ( surfIndex = 0; surfIndex < surfCount; surfIndex++ )
    {
        if ( s_world.dpvs.surfaces[surfIndex].material->info.gameFlags & 8 )
            continue;

        if ( !( load->diskMaterials[diskSurfaces[surfIndex].materialIndex].contentFlags & 0x2001 ) )
            continue;

        ExpandBounds( s_world.dpvs.surfaces[surfIndex].bounds[0], s_world.dpvs.surfaces[surfIndex].bounds[1],
                      load->outdoorMins, load->outdoorMaxs );
    }
}

/* R_CalculateWorldBounds  0x0044f5d0 */
void R_CalculateWorldBounds( float *mins, float *maxs )
{
    int surfIndex;

    if ( !s_world.surfaceCount )
    {
        mins[0] = 0.0f;
        mins[1] = 0.0f;
        mins[2] = 0.0f;
        maxs[0] = 0.0f;
        maxs[1] = 0.0f;
        maxs[2] = 0.0f;
        return;
    }

    ClearBounds( mins, maxs );

    for ( surfIndex = 0; surfIndex < s_world.surfaceCount; surfIndex++ )
        ExpandBounds( s_world.dpvs.surfaces[surfIndex].bounds[0], s_world.dpvs.surfaces[surfIndex].bounds[1], mins, maxs );
}

/* R_CompareSurfaces  0x0044f640 */
bool R_CompareSurfaces( const GfxSurface &surf0, const GfxSurface &surf1 )
{
    Material             *material[2];
    MaterialTechniqueSet *techSet[2];
    int                   hasTechniqueSet[2];
    int                   hasTechniqueLit[2];
    int                   hasTechniqueEmissive[2];
    int                   comparison;

    material[0] = surf0.material;
    material[1] = surf1.material;

    hasTechniqueSet[0] = material[0]->techniqueSet != NULL;
    hasTechniqueSet[1] = material[1]->techniqueSet != NULL;

    comparison = hasTechniqueSet[1] - hasTechniqueSet[0];
    if ( comparison )
        return comparison < 0;

    if ( !hasTechniqueSet[0] )
        return false;

    techSet[0] = Material_GetTechniqueSet( material[0] );
    techSet[1] = Material_GetTechniqueSet( material[1] );
    Assert( techSet[0] && techSet[1] );

    hasTechniqueLit[0] = Material_GetTechnique( material[0], TECHNIQUE_LIT_BEGIN ) != NULL;
    hasTechniqueLit[1] = Material_GetTechnique( material[1], TECHNIQUE_LIT_BEGIN ) != NULL;

    comparison = hasTechniqueLit[1] - hasTechniqueLit[0];
    if ( comparison )
        return comparison < 0;

    if ( !hasTechniqueLit[0] )
    {
        hasTechniqueEmissive[0] = Material_GetTechnique( material[0], TECHNIQUE_EMISSIVE ) != NULL;
        hasTechniqueEmissive[1] = Material_GetTechnique( material[1], TECHNIQUE_EMISSIVE ) != NULL;

        comparison = hasTechniqueEmissive[1] - hasTechniqueEmissive[0];
        if ( comparison )
            return comparison < 0;
    }

    comparison = material[0]->info.drawSurf.fields.primarySortKey - material[1]->info.drawSurf.fields.primarySortKey;
    if ( comparison )
        return comparison < 0;

    Com_GetPrimaryLight( surf0.primaryLightIndex );
    Com_GetPrimaryLight( surf1.primaryLightIndex );

    comparison = surf0.primaryLightIndex - surf1.primaryLightIndex;
    if ( comparison )
        return comparison < 0;

    comparison = material[0]->info.drawSurf.fields.materialSortedIndex - material[1]->info.drawSurf.fields.materialSortedIndex;
    if ( comparison )
    {
        Assert( surf0.tris.firstVertex != surf1.tris.firstVertex );
        return comparison < 0;
    }

    Assert( material[0] == material[1] );

    comparison = surf0.reflectionProbeIndex - surf1.reflectionProbeIndex;
    if ( comparison )
        return comparison < 0;

    comparison = surf0.lightmapIndex - surf1.lightmapIndex;
    if ( comparison )
        return comparison < 0;

    comparison = surf0.tris.firstVertex - surf1.tris.firstVertex;
    if ( comparison )
        return comparison < 0;

    comparison = surf0.tris.vertexCount - surf1.tris.vertexCount;
    Assert( comparison );

    return comparison < 0;
}

/* R_ValidateSurfaceLightmapUsage  0x0044f870 */
void R_ValidateSurfaceLightmapUsage( const GfxSurface *surface )
{
    MaterialTechniqueType    techType;
    const MaterialTechnique *technique;
    unsigned int             passIter;

    if ( surface->lightmapIndex != 31 )
        return;

    for ( techType = TECHNIQUE_DEPTH_PREPASS; techType < TECHNIQUE_COUNT; techType = ( MaterialTechniqueType )( techType + 1 ) )
    {
        technique = Material_GetTechnique( surface->material, techType );
        if ( !technique )
            continue;

        for ( passIter = 0; passIter < technique->passCount; passIter++ )
        {
            if ( technique->passArray[passIter].customSamplerFlags & 6 )
            {
                Com_Error( ERR_DROP,
                           "World surface using material '%s' doesn't have a lightmap.  This usually means the map was compiled "
                           "with a different version of this material than you have locally.",
                           surface->material->info.name );
            }
        }
    }
}

/* R_DoWorldTrisCoincide  0x0044f960 */
bool R_DoWorldTrisCoincide( const float **xyz0, const float **xyz1 )
{
    if ( Vec3Compare( xyz0[0], xyz1[0] ) )
        return Vec3Compare( xyz0[1], xyz1[1] ) && Vec3Compare( xyz0[2], xyz1[2] );

    if ( Vec3Compare( xyz0[0], xyz1[1] ) )
        return Vec3Compare( xyz0[1], xyz1[2] ) && Vec3Compare( xyz0[2], xyz1[0] );

    if ( Vec3Compare( xyz0[0], xyz1[2] ) )
        return Vec3Compare( xyz0[1], xyz1[0] ) && Vec3Compare( xyz0[2], xyz1[1] );

    return false;
}

/* R_DoesTriCoverAnyOtherTri  0x0044fa90 */
bool R_DoesTriCoverAnyOtherTri( unsigned int modelSurfIndexBegin, unsigned int modelSurfIndexEnd, unsigned int firstVertex,
                                unsigned int baseIndex, unsigned int materialSortedIndex )
{
    const float      *xyzRef[3];
    const float      *xyzSurf[3];
    vec3_t            mins;
    vec3_t            maxs;
    unsigned int      surfIter;
    const GfxSurface *surf;
    unsigned int      surfFirstVertex;
    unsigned int      triIter;
    unsigned int      surfBaseIndex;

    xyzRef[0] = s_world.vd.vertices[firstVertex + s_world.indices[baseIndex + 0]].xyz;
    xyzRef[1] = s_world.vd.vertices[firstVertex + s_world.indices[baseIndex + 1]].xyz;
    xyzRef[2] = s_world.vd.vertices[firstVertex + s_world.indices[baseIndex + 2]].xyz;

    ClearBounds( mins, maxs );
    AddPointToBounds( xyzRef[0], mins, maxs );
    AddPointToBounds( xyzRef[1], mins, maxs );
    AddPointToBounds( xyzRef[2], mins, maxs );

    for ( surfIter = modelSurfIndexBegin; surfIter != modelSurfIndexEnd; surfIter++ )
    {
        surf = &s_world.dpvs.surfaces[surfIter];

        if ( materialSortedIndex <= surf->material->info.drawSurf.fields.materialSortedIndex )
            continue;

        if ( !BoundsOverlap( surf->bounds[0], surf->bounds[1], mins, maxs ) )
            continue;

        surfFirstVertex = surf->tris.firstVertex;

        for ( triIter = 0; triIter < surf->tris.triCount; triIter++ )
        {
            surfBaseIndex = surf->tris.baseIndex + 3 * triIter;

            xyzSurf[0] = s_world.vd.vertices[surfFirstVertex + s_world.indices[surfBaseIndex + 0]].xyz;
            xyzSurf[1] = s_world.vd.vertices[surfFirstVertex + s_world.indices[surfBaseIndex + 1]].xyz;
            xyzSurf[2] = s_world.vd.vertices[surfFirstVertex + s_world.indices[surfBaseIndex + 2]].xyz;

            if ( R_DoWorldTrisCoincide( xyzRef, xyzSurf ) )
                return true;
        }
    }

    return false;
}

/* R_IsSurfaceDecalLayer  0x0044fc10 */
bool R_IsSurfaceDecalLayer( unsigned int surfIndex, unsigned int modelSurfIndexBegin, unsigned int modelSurfIndexEnd )
{
    const GfxSurface *surf;
    unsigned int      materialSortedIndex;
    unsigned int      triIter;

    surf = &s_world.dpvs.surfaces[surfIndex];
    materialSortedIndex = surf->material->info.drawSurf.fields.materialSortedIndex;

    for ( triIter = 0; triIter < surf->tris.triCount; triIter++ )
    {
        if ( !R_DoesTriCoverAnyOtherTri( modelSurfIndexBegin, modelSurfIndexEnd, surf->tris.firstVertex, surf->tris.baseIndex,
                                         materialSortedIndex ) )
            return false;
    }

    return true;
}

static byte *R_LoadSurfaceAlloc( unsigned int bytes )
{
    return ( byte * )Hunk_Alloc( bytes );
}

static void R_MaterialUsage( Material *material, unsigned int firstVertex, int vertexCount, int surfPlusIndexSize )
{
    MaterialUsage *materialUsage;
    VertUsage     *vertUsage;

    materialUsage = R_GetMaterialUsageData( material );
    if ( !materialUsage )
        return;

    materialUsage->memory += surfPlusIndexSize + sizeof( GfxSurface );

    for ( vertUsage = materialUsage->verts; vertUsage; vertUsage = vertUsage->next )
    {
        if ( firstVertex == vertUsage->index )
            return;
    }

    vertUsage = ( VertUsage * )Z_Malloc( sizeof( VertUsage ) );
    vertUsage->index = firstVertex;
    vertUsage->next = materialUsage->verts;
    materialUsage->verts = vertUsage;

    materialUsage->memory += sizeof( GfxWorldVertex ) * vertexCount;
}

static void R_SetSkyImage( const Material *skyMaterial )
{
    unsigned int              colorMapHash;
    int                       textureIndex;
    const MaterialTextureDef *texdef;

    colorMapHash = R_HashString( "colorMap" );

    for ( textureIndex = 0; textureIndex < skyMaterial->textureCount; textureIndex++ )
    {
        texdef = &skyMaterial->textureTable[textureIndex];
        if ( texdef->nameHash == colorMapHash )
        {
            s_world.skyImage = texdef->u.image;
            s_world.skySamplerState = texdef->samplerState;
            return;
        }
    }
}

static void R_CreateWorldVertexBuffer( IDirect3DVertexBuffer9 **vb, const void *srcData, int sizeInBytes )
{
    int   dummyData;
    void *dstData;

    Assert( (srcData == NULL) == (sizeInBytes == 0) );

    if ( !sizeInBytes )
    {
        dummyData   = 0;
        srcData     = &dummyData;
        sizeInBytes = sizeof( dummyData );
    }

    dstData = R_AllocStaticVertexBuffer( vb, sizeInBytes, "R_CreateWorldVertexBuffer" );
    Com_Memcpy( dstData, srcData, sizeInBytes );
    R_FinishStaticVertexBuffer( *vb );
}

/* R_LoadSurfaces  0x0044fc80 */
void R_LoadSurfaces( GfxBspLoad *load )
{
    DiskTriangleSoup     *diskSurfaces;
    unsigned int          surfCount;
    LumpType              lumpType;
    const DiskGfxVertex  *vertsDisk;
    unsigned int          vertCount;
    const byte           *vertLayerDataDisk;
    unsigned int          vertLayerDataSize;
    byte                  dummyData[4];
    byte                 *vertLayerDataMem;
    GfxWorldVertex       *vertsMem;
    unsigned int          vertIndex;
    vec3_t                tangent;
    vec3_t                normal;
    vec3_t                binormal;
    const ushort         *indices;
    unsigned int          indexCount;
    unsigned int          surfIndex;
    unsigned int          firstSurfIndex;
    ushort               *worldIndices;
    int                   baseIndex;
    GfxSurface           *surface;
    srfTriangles_t       *tris;
    ushort                surfIndexCount;
    int                   lmapIndex;
    Material             *material;
    const Material       *skyMaterial;

    Assert( load );

    if ( load->bspVersion < 22 )
        Com_PrintWarning( CON_CHANNEL_GFX, "Bsp compiled with old version of cod2map.\n" );

    R_LoadTriangleSurfaces( load->bspVersion, load->trisType, &diskSurfaces, &surfCount );
    if ( !surfCount )
        Com_Error( ERR_DROP, "LoadMap: no surfaces in %s", s_world.name );

    lumpType = load->trisType != TRIS_TYPE_LAYERED ? LUMP_UNLAYERED_DRAWVERTS : LUMP_DRAWVERTS;
    vertsDisk = ( const DiskGfxVertex * )Com_GetBspLump( lumpType, sizeof( DiskGfxVertex ), &vertCount );
    if ( !vertCount )
        Com_Error( ERR_DROP, "LoadMap: no vertices in %s", s_world.name );

    s_world.vertexCount = vertCount;

    if ( load->trisType != TRIS_TYPE_LAYERED )
    {
        vertLayerDataSize = sizeof( dummyData );
        vertLayerDataDisk = dummyData;
    }
    else
    {
        vertLayerDataDisk = ( const byte * )Com_GetBspLump( LUMP_VERTEX_LAYER_DATA, 1, &vertLayerDataSize );
        if ( !vertLayerDataSize )
        {
            vertLayerDataSize = sizeof( dummyData );
            vertLayerDataDisk = dummyData;
        }
    }

    vertLayerDataMem = R_LoadSurfaceAlloc( vertLayerDataSize );
    Com_Memcpy( vertLayerDataMem, vertLayerDataDisk, vertLayerDataSize );
    s_world.vertexLayerDataSize = vertLayerDataSize;
    s_world.vld.data = vertLayerDataMem;

    vertsMem = ( GfxWorldVertex * )R_LoadSurfaceAlloc( sizeof( GfxWorldVertex ) * vertCount );
    Assert( vertsMem );
    s_world.vd.vertices = vertsMem;

    for ( vertIndex = 0; vertIndex < vertCount; vertIndex++ )
    {
        Vec3Copy( vertsDisk[vertIndex].xyz, vertsMem[vertIndex].xyz );

        vertsMem[vertIndex].color.packed = ( vertsDisk[vertIndex].color[3] << 24 ) | ( vertsDisk[vertIndex].color[2] << 16 )
                                         | ( vertsDisk[vertIndex].color[1] << 8 ) | vertsDisk[vertIndex].color[0];

        Vec2Copy( vertsDisk[vertIndex].texCoord, vertsMem[vertIndex].texCoord );
        Vec2Copy( vertsDisk[vertIndex].lmapCoord, vertsMem[vertIndex].lmapCoord );

        Vec3Copy( vertsDisk[vertIndex].tangent, tangent );
        vertsMem[vertIndex].tangent = Vec3PackUnitVec( tangent );

        Vec3Copy( vertsDisk[vertIndex].normal, normal );
        vertsMem[vertIndex].normal = Vec3PackUnitVec( normal );

        Vec3Cross( vertsDisk[vertIndex].normal, vertsDisk[vertIndex].tangent, binormal );
        vertsMem[vertIndex].binormalSign = Vec3Dot( binormal, vertsDisk[vertIndex].binormal ) < 0.0f ? -1.0f : 1.0f;
    }

    lumpType = load->trisType != TRIS_TYPE_LAYERED ? LUMP_UNLAYERED_DRAWINDICES : LUMP_DRAWINDICES;
    indices = ( const ushort * )Com_GetBspLump( lumpType, sizeof( ushort ), &indexCount );

    Assertx( (surfCount <= 65536), "(surfCount) = %i", surfCount );

    s_world.surfaceCount = surfCount;
    s_world.dpvs.surfaces = ( GfxSurface * )Hunk_Alloc( sizeof( GfxSurface ) * surfCount );

    s_world.indexCount = 0;
    for ( surfIndex = 0; surfIndex < surfCount; surfIndex++ )
    {
        s_world.indexCount += diskSurfaces[surfIndex].indexCount;
        s_world.dpvs.surfaces[surfIndex].tris.baseIndex = -1;
    }

    worldIndices = ( ushort * )R_LoadSurfaceAlloc( sizeof( ushort ) * s_world.indexCount );
    s_world.indices = worldIndices;

    baseIndex = 0;

    for ( surfIndex = 0; surfIndex < surfCount; surfIndex++ )
        Assert( diskSurfaces[surfIndex].firstVertex + diskSurfaces[surfIndex].vertexCount <= s_world.vertexCount );

    for ( firstSurfIndex = 0; firstSurfIndex < surfCount; firstSurfIndex++ )
    {
        surface = &s_world.dpvs.surfaces[firstSurfIndex];
        if ( surface->tris.baseIndex >= 0 )
            continue;

        for ( surfIndex = firstSurfIndex; surfIndex < surfCount; surfIndex++ )
        {
            surface = &s_world.dpvs.surfaces[surfIndex];
            if ( surface->tris.baseIndex >= 0 )
                continue;

            if ( diskSurfaces[surfIndex].materialIndex != diskSurfaces[firstSurfIndex].materialIndex
              && I_stricmp( load->diskMaterials[diskSurfaces[surfIndex].materialIndex].material, load->diskMaterials[firstSurfIndex].material ) )
                continue;

            if ( diskSurfaces[surfIndex].reflectionProbeIndex != diskSurfaces[firstSurfIndex].reflectionProbeIndex )
                continue;

            if ( diskSurfaces[surfIndex].lightmapIndex != diskSurfaces[firstSurfIndex].lightmapIndex )
                continue;

            tris = &surface->tris;
            surfIndexCount = diskSurfaces[surfIndex].indexCount;
            tris->baseIndex = baseIndex;

            Assert( surface->flags == 0 );
            if ( load->bspVersion <= 19 || diskSurfaces[surfIndex].castsSunShadow )
                surface->flags |= 1;

            Assertx( (!(surfIndexCount % 3)), "(surfIndexCount) = %i", surfIndexCount );
            tris->triCount = surfIndexCount / 3;
            Assertx( (tris->triCount > 0), "(tris->triCount) = %i", tris->triCount );

            Com_Memcpy( &worldIndices[baseIndex], &indices[diskSurfaces[surfIndex].firstIndex], sizeof( ushort ) * surfIndexCount );
            baseIndex += surfIndexCount;
        }
    }

    skyMaterial = NULL;
    s_world.skySurfCount = 0;

    for ( surfIndex = 0; surfIndex < surfCount; surfIndex++ )
    {
        surface = &s_world.dpvs.surfaces[surfIndex];
        tris = &surface->tris;

        tris->vertexLayerData = diskSurfaces[surfIndex].vertexLayerData;
        tris->firstVertex = diskSurfaces[surfIndex].firstVertex;
        tris->vertexCount = diskSurfaces[surfIndex].vertexCount;

        lmapIndex = diskSurfaces[surfIndex].lightmapIndex;
        Assertx( ((lmapIndex >= 0 && lmapIndex < ((93 * 1024 * 1024) / ((1024 * 1024 * 1 * 1) + (512 * 512 * 4 * 2)))) || lmapIndex == 31),
                 "(lmapIndex) = %i", lmapIndex );
        Assertx( ((load->lmapMergeInfo[lmapIndex].index >= 0 && load->lmapMergeInfo[lmapIndex].index < ((93 * 1024 * 1024) / ((1024 * 1024 * 1 * 1) + (512 * 512 * 4 * 2)))) || load->lmapMergeInfo[lmapIndex].index == 31),
                 "(load->lmapMergeInfo[lmapIndex].index) = %i", load->lmapMergeInfo[lmapIndex].index );

        material = R_GetBspMaterial( diskSurfaces[surfIndex].materialIndex );
        R_FinalizeSurfVerts( material, surface, vertsDisk, &load->lmapMergeInfo[lmapIndex], vertsMem, vertCount );

        surface->material = material;
        surface->lightmapIndex = load->lmapMergeInfo[lmapIndex].index;
        surface->reflectionProbeIndex = diskSurfaces[surfIndex].reflectionProbeIndex;
        surface->primaryLightIndex = diskSurfaces[surfIndex].primaryLightIndex;

        R_MaterialUsage( material, tris->firstVertex, tris->vertexCount, 6 * tris->triCount + 16 );

        if ( material->info.gameFlags & 8 )
        {
            if ( skyMaterial && skyMaterial != material )
            {
                Com_Error( ERR_DROP, "map has at least two different skies: %s and %s\nOnly one sky per map is supported\n",
                           material->info.name, skyMaterial->info.name );
            }

            skyMaterial = material;
            s_world.skySurfCount++;

            Assertx( (surface->primaryLightIndex == 0 || surface->primaryLightIndex == s_world.sunPrimaryLightIndex || (load->bspVersion <= 12 && surface->primaryLightIndex == 1)),
                     "(surface->primaryLightIndex) = %i", surface->primaryLightIndex );

            surface->primaryLightIndex = s_world.sunPrimaryLightIndex;
        }

        R_ValidateSurfaceLightmapUsage( surface );
    }

    if ( !s_world.skySurfCount )
    {
        Assert( skyMaterial == NULL );

        s_world.skyImage = NULL;
        s_world.skyStartSurfs = NULL;
    }
    else
    {
        Assert( skyMaterial != NULL );

        R_SetSkyImage( skyMaterial );

        s_world.skyStartSurfs = ( int * )Hunk_Alloc( sizeof( int ) * s_world.skySurfCount );
        s_world.skySurfCount = 0;

        for ( surfIndex = 0; surfIndex < surfCount; surfIndex++ )
        {
            surface = &s_world.dpvs.surfaces[surfIndex];
            if ( surface->material == skyMaterial )
                s_world.skyStartSurfs[s_world.skySurfCount++] = surfIndex;
        }
    }

    R_CalculateWorldBounds( s_world.mins, s_world.maxs );
    R_CalculateOutdoorBounds( load, diskSurfaces );
    R_UnloadTriangleSurfaces( load->bspVersion, diskSurfaces );

    R_CreateWorldVertexBuffer( &s_world.vd.worldVb, s_world.vd.vertices, sizeof( GfxWorldVertex ) * s_world.vertexCount );
    R_CreateWorldVertexBuffer( &s_world.vld.layerVb, s_world.vld.data, s_world.vertexLayerDataSize );

    R_ShutdownMaterialUsage();
    R_CreateMaterialList();
}

/* R_LoadSubmodels  0x00450590 */
void R_LoadSubmodels( TrisType trisType )
{
    const DiskBrushModel *in;
    unsigned int          modelCount;
    GfxBrushModel        *out;
    unsigned int          modelIndex;
    int                   axis;

    in = ( const DiskBrushModel * )Com_GetBspLump( LUMP_MODELS, sizeof( DiskBrushModel ), &modelCount );
    out = ( GfxBrushModel * )Hunk_Alloc( sizeof( GfxBrushModel ) * modelCount );

    s_world.models = out;
    s_world.modelCount = modelCount;

    for ( modelIndex = 0; modelIndex < modelCount; modelIndex++ )
    {
        for ( axis = 0; axis < 3; axis++ )
        {
            out->bounds[0][axis] = in->mins[axis];
            out->bounds[1][axis] = in->maxs[axis];
        }

        out->surfaceCount = in->triSoupCount[trisType];
        out->startSurfIndex = out->surfaceCount ? in->firstTriSoup[trisType] : 0xFFFF;

        in++;
        out++;
    }
}

/* R_ValueForKey  0x00450630 */
const char *R_ValueForKey( const char *key, const char *(*spawnVars)[2], int spawnVarCount )
{
    int i;

    for ( i = 1; i < spawnVarCount; i++ )
    {
        if ( !I_stricmp( spawnVars[i][0], key ) )
            return spawnVars[i][1];
    }

    return NULL;
}

/* R_VectorForKey  0x00450670 */
bool R_VectorForKey( const char *key, const char *defaultString, const char *(*spawnVars)[2], int spawnVarCount, float *v )
{
    bool        success;
    const char *string;

    Assert( defaultString );

    success = true;
    string = R_ValueForKey( key, spawnVars, spawnVarCount );
    if ( !string )
    {
        success = false;
        string = defaultString;
    }

    v[0] = 0.0f;
    v[1] = 0.0f;
    v[2] = 0.0f;

    Legacy_sscanf( string, "%f %f %f", &v[0], &v[1], &v[2] );

    return success;
}

/* R_DecodeGroundLighting  0x004506e0 */
bool R_DecodeGroundLighting( const char *key, const char *defaultString, const char *(*spawnVars)[2], int spawnVarCount,
                             int bspVersion, unsigned char *outPrimaryLightIndex, unsigned char *outValue )
{
    bool         success;
    const char  *string;
    unsigned int valueInt[4];
    unsigned int primaryLightIndex;
    int          fieldsRead;
    int          dimIter;

    Assert( defaultString );

    success = true;
    string = R_ValueForKey( key, spawnVars, spawnVarCount );
    if ( !string )
    {
        success = false;
        string = defaultString;
    }

    fieldsRead = sscanf( string, "%02x%02x%02x%02x%02x", &valueInt[2], &valueInt[1], &valueInt[0], &valueInt[3], &primaryLightIndex );

    if ( fieldsRead == 4 )
    {
        primaryLightIndex = s_world.sunPrimaryLightIndex;
    }
    else if ( fieldsRead == 5 )
    {
        if ( bspVersion <= 14 )
        {
            if ( primaryLightIndex == 255 )
                primaryLightIndex = 0;
            else
                primaryLightIndex++;
        }
    }
    else
    {
        Com_Error( ERR_DROP, "R_Vec4ForKeyHex: invalid value\n" );
    }

    for ( dimIter = 0; dimIter != 4; dimIter++ )
        outValue[dimIter] = ( unsigned char )valueInt[dimIter];

    *outPrimaryLightIndex = ( unsigned char )primaryLightIndex;

    return success;
}

/* R_CheckValidStaticModel  0x004507b0 */
static void R_CheckValidStaticModel( const char *(*spawnVars)[2], int spawnVarCount, XModel **model, float *origin )
{
    vec3_t      tempOrigin;
    const char *modelName;
    XModel     *tempModel;

    if ( !R_VectorForKey( "origin", "0 0 0", spawnVars, spawnVarCount, tempOrigin ) )
        Com_Error( ERR_DROP, "R_CheckValidStaticModel: no origin specified" );

    modelName = R_ValueForKey( "model", spawnVars, spawnVarCount );
    if ( !modelName )
    {
        Com_Error( ERR_DROP, "R_CheckValidStaticModel: no model specified in misc_model at (%.0f %.0f %.0f)",
                   tempOrigin[0], tempOrigin[1], tempOrigin[2] );
    }

    if ( Com_IsLegacyXModelName( modelName ) )
        modelName += 7;

    tempModel = R_RegisterModel( modelName );
    if ( !tempModel )
    {
        Com_PrintError( CON_CHANNEL_GFX, "bad static model '%s' at (%.0f %.0f %.0f)\n", modelName,
                        tempOrigin[0], tempOrigin[1], tempOrigin[2] );

        tempModel = R_RegisterModel( "default_static_model" );
        if ( !tempModel )
            Com_Error( ERR_DROP, "R_CheckValidStaticModel: could not find xmodel 'default_static_model'" );
    }

    Assert( model );
    *model = tempModel;

    Assert( origin );
    Vec3Copy( tempOrigin, origin );
}

static float R_FloatForKey( const char *key, float defaultValue, const char *(*spawnVars)[2], int spawnVarCount )
{
    const char *string;

    string = R_ValueForKey( key, spawnVars, spawnVarCount );
    if ( !string )
        return defaultValue;

    return ( float )Legacy_atof( string );
}

static int R_IntForKey( const char *key, int defaultValue, const char *(*spawnVars)[2], int spawnVarCount )
{
    const char *string;

    string = R_ValueForKey( key, spawnVars, spawnVarCount );
    if ( !string )
        return defaultValue;

    return atoi( string );
}

/* R_LoadMiscModel  0x004508f0 */
static void R_LoadMiscModel( const char *(*spawnVars)[2], int spawnVarCount, int bspVersion )
{
    XModel                 *model;
    vec3_t                  origin;
    GfxStaticModelDrawInst *smodelDrawInst;
    GfxStaticModelInst     *smodelInst;
    float                   angle;
    vec3_t                  angles;
    vec3_t                  axis[3];
    float                   scale;
    int                     spawnflags;
    unsigned char           staticModelFlags;
    bool                    isModelGroundLit;
    bool                    groundLightContainsValidData;
    vec3_t                  lightingOrigin;

    R_CheckValidStaticModel( spawnVars, spawnVarCount, &model, origin );

    smodelDrawInst = &s_world.dpvs.smodelDrawInsts[s_world.dpvs.smodelCount];
    smodelInst = &s_world.dpvs.smodelInsts[s_world.dpvs.smodelCount];
    s_world.dpvs.smodelCount++;

    angle = R_FloatForKey( "angle", 0.0f, spawnVars, spawnVarCount );
    if ( angle == 0.0f )
    {
        R_VectorForKey( "angles", "0 0 0", spawnVars, spawnVarCount, angles );
    }
    else
    {
        angles[0] = 0.0f;
        angles[1] = angle;
        angles[2] = 0.0f;
    }

    AnglesToAxis( angles, axis );

    scale = R_FloatForKey( "modelscale", 1.0f, spawnVars, spawnVarCount );
    spawnflags = R_IntForKey( "spawnflags", 0, spawnVars, spawnVarCount );

    staticModelFlags = 0;
    if ( spawnflags & 2 )
        staticModelFlags |= 1;

    R_CreateStaticModel( model, origin, axis, scale, smodelDrawInst, smodelInst, staticModelFlags );

    isModelGroundLit = ( XModelGetFlags( model ) & 1 ) != 0;
    groundLightContainsValidData = R_DecodeGroundLighting( "gndLt", "FF00000000", spawnVars, spawnVarCount, bspVersion,
                                                           &smodelDrawInst->primaryLightIndex,
                                                           smodelInst->groundLighting.array );

    if ( !isModelGroundLit || !groundLightContainsValidData || !smodelInst->groundLighting.packed )
    {
        smodelInst->groundLighting.packed = 0;

        smodelDrawInst->primaryLightIndex = R_GetPrimaryLightForModel( model, origin, axis, scale, smodelInst->mins, smodelInst->maxs,
                                                                       s_world.lightRegion );

        if ( !smodelDrawInst->primaryLightIndex && s_world.sunPrimaryLightIndex == 1 )
        {
            Vec3Avg( smodelInst->mins, smodelInst->maxs, lightingOrigin );

            smodelDrawInst->primaryLightIndex = R_GetPrimaryLightFromGrid( &s_world.lightGrid, lightingOrigin, 1 );
            if ( smodelDrawInst->primaryLightIndex != 1 )
                smodelDrawInst->primaryLightIndex = 0;
        }

        AssertIn( smodelDrawInst->primaryLightIndex, s_world.primaryLightCount );
    }

    s_world.shadowGeom[smodelDrawInst->primaryLightIndex].smodelCount++;
}

/* R_ParseSunLight  0x00450b30 */
const char *R_ParseSunLight( SunLightParseParams *params, const char *text )
{
    const char *token;
    char        key[2048];
    char        value[2048];

    Assert( params );

    while ( 1 )
    {
        token = Com_Parse( &text )->token;
        if ( !token[0] || token[0] == '}' )
            break;

        if ( token[0] == '{' )
        {
            params->ambientScale = 0.0f;
            params->sunLight = 0.0f;
            params->diffuseFraction = 0.5f;
            params->diffuseColorHasBeenSet = false;
            Vec3Clear( params->ambientColor );
            Vec3Clear( params->sunColor );
            Vec3Clear( params->diffuseColor );
            continue;
        }

        I_strncpyz( key, token, sizeof( key ) );

        token = Com_Parse( &text )->token;
        if ( !token[0] || token[0] == '}' )
            break;

        I_strncpyz( value, token, sizeof( value ) );

        if ( !I_stricmp( key, "ambient" ) )
        {
            params->ambientScale = Legacy_atof( value );
            if ( params->ambientScale > 2.0f )
            {
                Com_PrintWarning( CON_CHANNEL_GFX,
                                  "WARNING: ambient too big, assuming it uses the old 0-255 scale instead of the proper 0-1 scale (value = '%s')\n",
                                  value );
                params->ambientScale = params->ambientScale * 0.01568627543747425;
            }
        }
        else if ( !I_stricmp( key, "_color" ) )
        {
            Vec3Clear( params->ambientColor );
            Legacy_sscanf( value, "%f %f %f", &params->ambientColor[0], &params->ambientColor[1], &params->ambientColor[2] );
        }
        else if ( !I_stricmp( key, "diffuseFraction" ) )
        {
            params->diffuseFraction = Legacy_atof( value );
        }
        else if ( !I_stricmp( key, "suncolor" ) )
        {
            Vec3Clear( params->sunColor );
            Legacy_sscanf( value, "%f %f %f", &params->sunColor[0], &params->sunColor[1], &params->sunColor[2] );
            ColorNormalize( params->sunColor, params->sunColor );
        }
        else if ( !I_stricmp( key, "sundiffusecolor" ) )
        {
            Vec3Clear( params->diffuseColor );
            Legacy_sscanf( value, "%f %f %f", &params->diffuseColor[0], &params->diffuseColor[1], &params->diffuseColor[2] );
            ColorNormalize( params->diffuseColor, params->diffuseColor );
            params->diffuseColorHasBeenSet = true;
        }
        else if ( !I_stricmp( key, "sunlight" ) )
        {
            params->sunLight = Legacy_atof( value );
        }
        else if ( !I_stricmp( key, "sundirection" ) )
        {
            Vec3Clear( params->angles );
            Legacy_sscanf( value, "%f %f %f", &params->angles[0], &params->angles[1], &params->angles[2] );
        }
        else if ( !I_stricmp( key, "name" ) )
        {
            I_strncpyz( params->name, value, sizeof( params->name ) );
        }
    }

    return text;
}

/* R_LoadPrimaryLights  0x00450e90 */
void R_LoadPrimaryLights( unsigned int bspVersion )
{
    unsigned int           lightIndex;
    const ComPrimaryLight *primaryLight;

    if ( bspVersion <= 14 )
    {
        s_world.sunPrimaryLightIndex = 1;
        s_world.primaryLightCount = 2;
        return;
    }

    s_world.primaryLightCount = Com_GetPrimaryLightCount();
    s_world.sunPrimaryLightIndex = s_world.primaryLightCount > 1 && Com_GetPrimaryLight( 1 )->type == GFX_LIGHT_TYPE_DIR;

    for ( lightIndex = 0; lightIndex < s_world.primaryLightCount; lightIndex++ )
    {
        primaryLight = Com_GetPrimaryLight( lightIndex );
        if ( primaryLight->defName )
            R_RegisterLightDef( primaryLight->defName );
    }
}

/* R_LoadLightRegions  0x00450f90 */
void R_LoadLightRegions( void )
{
    const DiskLightRegion     *diskRegions;
    unsigned int               regionCount;
    const DiskLightRegionHull *diskHulls;
    unsigned int               hullCount;
    const GfxLightRegionAxis  *diskAxes;
    unsigned int               axisCount;
    GfxLightRegionHull        *hulls;
    GfxLightRegionAxis        *axes;
    unsigned int               regionIter;
    unsigned int               usedHullCount;
    unsigned int               hullIter;
    unsigned int               usedAxisCount;

    s_world.lightRegion = ( GfxLightRegion * )Hunk_Alloc( sizeof( GfxLightRegion ) * s_world.primaryLightCount );

    diskRegions = ( const DiskLightRegion * )Com_GetBspLump( LUMP_LIGHTREGIONS, sizeof( DiskLightRegion ), &regionCount );
    s_world.lightGrid.hasLightRegions = diskRegions != NULL;
    if ( !diskRegions )
        return;

    diskHulls = ( const DiskLightRegionHull * )Com_GetBspLump( LUMP_LIGHTREGION_HULLS, sizeof( DiskLightRegionHull ), &hullCount );
    diskAxes = ( const GfxLightRegionAxis * )Com_GetBspLump( LUMP_LIGHTREGION_AXES, sizeof( GfxLightRegionAxis ), &axisCount );

    hulls = ( GfxLightRegionHull * )Hunk_Alloc( sizeof( GfxLightRegionHull ) * hullCount );
    axes = ( GfxLightRegionAxis * )Hunk_Alloc( sizeof( GfxLightRegionAxis ) * axisCount );

    AssertCmp( regionCount, ==, s_world.primaryLightCount );

    usedHullCount = 0;
    for ( regionIter = 0; regionIter < regionCount; regionIter++ )
    {
        s_world.lightRegion[regionIter].hullCount = diskRegions[regionIter].hullCount;
        SanityCheck( s_world.lightRegion[regionIter].hulls == NULL );

        if ( s_world.lightRegion[regionIter].hullCount )
        {
            s_world.lightRegion[regionIter].hulls = &hulls[usedHullCount];
            usedHullCount += diskRegions[regionIter].hullCount;
        }
    }

    AssertCmp( usedHullCount, ==, hullCount );

    usedAxisCount = 0;
    for ( hullIter = 0; hullIter < hullCount; hullIter++ )
    {
        memcpy( hulls[hullIter].kdopMidPoint, diskHulls[hullIter].kdopMidPoint, sizeof( hulls[hullIter].kdopMidPoint ) );
        memcpy( hulls[hullIter].kdopHalfSize, diskHulls[hullIter].kdopHalfSize, sizeof( hulls[hullIter].kdopHalfSize ) );
        hulls[hullIter].axisCount = diskHulls[hullIter].axisCount;
        hulls[hullIter].axis = hulls[hullIter].axisCount ? &axes[usedAxisCount] : NULL;
        usedAxisCount += diskHulls[hullIter].axisCount;
    }

    AssertCmp( usedAxisCount, ==, axisCount );

    memcpy( axes, diskAxes, sizeof( GfxLightRegionAxis ) * axisCount );
}

/* R_StaticModelCompare  0x00451180 */
bool R_StaticModelCompare( const GfxStaticModelCombinedInst &smodelInst0, const GfxStaticModelCombinedInst &smodelInst1 )
{
    const ComPrimaryLight *primaryLight0;
    const ComPrimaryLight *primaryLight1;
    int                    comparison;

    primaryLight0 = Com_GetPrimaryLight( smodelInst0.smodelDrawInst.primaryLightIndex );
    primaryLight1 = Com_GetPrimaryLight( smodelInst1.smodelDrawInst.primaryLightIndex );

    comparison = primaryLight0->type - primaryLight1->type;
    if ( comparison )
        return comparison < 0;

    comparison = smodelInst0.smodelDrawInst.primaryLightIndex - smodelInst1.smodelDrawInst.primaryLightIndex;
    if ( comparison )
        return comparison < 0;

    comparison = smodelInst0.smodelDrawInst.model - smodelInst1.smodelDrawInst.model;
    if ( comparison )
        return comparison < 0;

    comparison = smodelInst0.smodelDrawInst.reflectionProbeIndex - smodelInst1.smodelDrawInst.reflectionProbeIndex;

    return comparison < 0;
}

/* R_AabbTreeChildrenCount_r  0x00451210 */
int R_AabbTreeChildrenCount_r( GfxAabbTree *tree )
{
    GfxAabbTree *children;
    unsigned int childIndex;
    int          count;

    count = 1;
    children = ( GfxAabbTree * )( ( byte * )tree + tree->childrenOffset );

    for ( childIndex = 0; childIndex < tree->childCount; childIndex++ )
        count += R_AabbTreeChildrenCount_r( &children[childIndex] );

    return count;
}

/* R_AabbTreeMove_r  0x00451260 */
GfxAabbTree *R_AabbTreeMove_r( GfxAabbTree *tree, GfxAabbTree *newTree, GfxAabbTree *newChildren )
{
    GfxAabbTree *children;
    GfxAabbTree *allocChildren;
    unsigned int childIndex;

    *newTree = *tree;

    children = ( GfxAabbTree * )( ( byte * )tree + tree->childrenOffset );
    newTree->childrenOffset = ( byte * )newChildren - ( byte * )newTree;

    allocChildren = &newChildren[tree->childCount];

    for ( childIndex = 0; childIndex < tree->childCount; childIndex++ )
        allocChildren = R_AabbTreeMove_r( &children[childIndex], &newChildren[childIndex], allocChildren );

    return allocChildren;
}

/* R_FixupGfxAabbTrees  0x004512d0 */
void R_FixupGfxAabbTrees( GfxCell *cell )
{
    GfxAabbTree *tree;
    GfxAabbTree *newTree;
    GfxAabbTree *allocChildren;

    tree = cell->aabbTree;
    Assert( tree );

    cell->aabbTreeCount = R_AabbTreeChildrenCount_r( tree );

    newTree = ( GfxAabbTree * )Hunk_AllocAlign( sizeof( GfxAabbTree ) * cell->aabbTreeCount, 4 );
    allocChildren = R_AabbTreeMove_r( tree, newTree, newTree + 1 );
    Assert( allocChildren - newTree == cell->aabbTreeCount );

    cell->aabbTree = newTree;
}

/* R_LoadEntities  0x00451360 */
void R_LoadEntities( unsigned int bspVersion )
{
    const char   *startPos;
    unsigned int  textLen;
    char         *textPool;
    unsigned int  smodelCount;
    const char   *text;
    const char   *token;
    const char   *spawnVars[MAX_SPAWN_VARS][2];
    int           spawnVarCount;
    int           spawnVarIndex;
    int           charsUsed;
    int           tokenLen;

    startPos = ( const char * )Com_GetBspLump( LUMP_ENTITIES, 1, &textLen );

    Hunk_CheckTempMemoryClear();
    textPool = ( char * )Hunk_AllocateTempMemory( textLen );

    smodelCount = 0;
    text = startPos;

    while ( 1 )
    {
        token = Com_Parse( &text )->token;
        if ( !text || token[0] != '{' )
            break;

        spawnVars[0][0] = "";
        spawnVarCount = 1;
        charsUsed = 0;

        while ( 1 )
        {
            token = Com_Parse( &text )->token;
            if ( !token[0] || token[0] == '}' )
                break;

            if ( I_stricmp( token, "classname" ) )
            {
                if ( spawnVarCount == MAX_SPAWN_VARS )
                    Com_Error( ERR_DROP, "R_LoadEntities: MAX_SPAWN_VARS (%i) reached\n", MAX_SPAWN_VARS );

                spawnVarIndex = spawnVarCount++;
            }
            else
            {
                spawnVarIndex = 0;
            }

            spawnVars[spawnVarIndex][0] = &textPool[charsUsed];
            tokenLen = strlen( token ) + 1;
            charsUsed += tokenLen;
            memcpy( ( char * )spawnVars[spawnVarIndex][0], token, tokenLen );

            token = Com_Parse( &text )->token;

            spawnVars[spawnVarIndex][1] = &textPool[charsUsed];
            tokenLen = strlen( token ) + 1;
            charsUsed += tokenLen;
            memcpy( ( char * )spawnVars[spawnVarIndex][1], token, tokenLen );
        }

        if ( !spawnVars[0][0][0] )
            Com_Error( ERR_DROP, "R_LoadEntities: entity without a classname\n" );

        if ( !I_stricmp( spawnVars[0][1], "misc_model" ) )
            smodelCount++;
    }

    s_world.dpvs.smodelDrawInsts = ( GfxStaticModelDrawInst * )Hunk_Alloc( sizeof( GfxStaticModelDrawInst ) * smodelCount );
    s_world.dpvs.smodelInsts = ( GfxStaticModelInst * )Hunk_Alloc( sizeof( GfxStaticModelInst ) * smodelCount );
    s_world.dpvs.smodelCount = 0;

    text = startPos;

    Assert( s_world.cells );

    while ( 1 )
    {
        token = Com_Parse( &text )->token;
        if ( token[0] != '{' )
            break;

        spawnVars[0][0] = "";
        spawnVarCount = 1;
        charsUsed = 0;

        while ( 1 )
        {
            token = Com_Parse( &text )->token;
            if ( !token[0] || token[0] == '}' )
                break;

            if ( I_stricmp( token, "classname" ) )
            {
                if ( spawnVarCount == MAX_SPAWN_VARS )
                    Com_Error( ERR_DROP, "R_LoadEntities: MAX_SPAWN_VARS (%i) reached\n", MAX_SPAWN_VARS );

                spawnVarIndex = spawnVarCount++;
            }
            else
            {
                spawnVarIndex = 0;
            }

            spawnVars[spawnVarIndex][0] = &textPool[charsUsed];
            tokenLen = strlen( token ) + 1;
            charsUsed += tokenLen;
            memcpy( ( char * )spawnVars[spawnVarIndex][0], token, tokenLen );

            token = Com_Parse( &text )->token;

            spawnVars[spawnVarIndex][1] = &textPool[charsUsed];
            tokenLen = strlen( token ) + 1;
            charsUsed += tokenLen;
            memcpy( ( char * )spawnVars[spawnVarIndex][1], token, tokenLen );
        }

        if ( !spawnVars[0][0][0] )
            Com_Error( ERR_DROP, "R_LoadEntities: entity without a classname\n" );

        if ( !I_stricmp( spawnVars[0][1], "misc_model" ) )
            R_LoadMiscModel( spawnVars, spawnVarCount, bspVersion );
    }

    Assert( s_world.dpvs.smodelCount == smodelCount );
    Assertx( (smodelCount <= 65536), "(smodelCount) = %i", smodelCount );

    Hunk_FreeTempMemory( textPool );
}

/* R_FinishLoadingAabbTrees_r  0x00451740 */
int R_FinishLoadingAabbTrees_r( GfxAabbTree *tree, int totalTreesUsed )
{
    const GfxSurface *surfaces;
    int               surfIndex;
    GfxAabbTree      *children;
    int               childIndex;

    Assert( tree );
    Assert( rgl.aabbTrees );

    ClearBounds( tree->mins, tree->maxs );

    if ( !tree->childCount )
    {
        surfaces = &s_world.dpvs.surfaces[tree->startSurfIndex];

        for ( surfIndex = 0; surfIndex < tree->surfaceCount; surfIndex++ )
            ExpandBounds( surfaces[surfIndex].bounds[0], surfaces[surfIndex].bounds[1], tree->mins, tree->maxs );

        return totalTreesUsed;
    }

    children = &rgl.aabbTrees[totalTreesUsed];
    tree->childrenOffset = ( byte * )children - ( byte * )tree;

    Assert( children[0].startSurfIndex == tree->startSurfIndex );

    totalTreesUsed += tree->childCount;

    for ( childIndex = 0; childIndex < tree->childCount; childIndex++ )
    {
        totalTreesUsed = R_FinishLoadingAabbTrees_r( &children[childIndex], totalTreesUsed );
        ExpandBounds( children[childIndex].mins, children[childIndex].maxs, tree->mins, tree->maxs );
    }

    return totalTreesUsed;
}

/* R_LoadAabbTrees  0x00451870 */
void R_LoadAabbTrees( TrisType trisType )
{
    LumpType               lumpType;
    const DiskGfxAabbTree *in;
    unsigned int           aabbTreeCount;
    GfxAabbTree           *out;
    unsigned int           aabbTreeIndex;
    unsigned int           surfaceCount;

    lumpType = trisType != TRIS_TYPE_LAYERED ? LUMP_UNLAYERED_AABBTREES : LUMP_AABBTREES;
    in = ( const DiskGfxAabbTree * )Com_GetBspLump( lumpType, sizeof( DiskGfxAabbTree ), &aabbTreeCount );

    out = ( GfxAabbTree * )Hunk_Alloc( sizeof( GfxAabbTree ) * aabbTreeCount );
    rgl.aabbTrees = out;
    rgl.aabbTreeCount = aabbTreeCount;

    for ( aabbTreeIndex = 0; aabbTreeIndex < aabbTreeCount; aabbTreeIndex++ )
    {
        surfaceCount = in[aabbTreeIndex].surfaceCount;
        if ( surfaceCount )
        {
            out[aabbTreeIndex].startSurfIndex = in[aabbTreeIndex].firstSurface;
            Assert( out[aabbTreeIndex].startSurfIndex == in[aabbTreeIndex].firstSurface );
        }
        else
        {
            out[aabbTreeIndex].startSurfIndex = 0;
        }

        out[aabbTreeIndex].surfaceCount = surfaceCount;
        Assert( out[aabbTreeIndex].surfaceCount == surfaceCount );

        out[aabbTreeIndex].childCount = in[aabbTreeIndex].childCount;
        Assert( out[aabbTreeIndex].childCount == in[aabbTreeIndex].childCount );
    }

    for ( aabbTreeIndex = 0; aabbTreeIndex < aabbTreeCount; )
        aabbTreeIndex = R_FinishLoadingAabbTrees_r( &rgl.aabbTrees[aabbTreeIndex], aabbTreeIndex + 1 );
}

/* R_LoadCells  0x004519a0 */
void R_LoadCells( unsigned int bspVersion, TrisType trisType )
{
    const DiskGfxCell *in;
    unsigned int       cellCount;
    GfxCell           *out;
    unsigned int       cellIndex;
    int                cullGroupCount;

    if ( bspVersion <= 14 )
        in = ( const DiskGfxCell * )Com_GetBspLump( LUMP_CELLS, 52, &cellCount );
    else if ( bspVersion <= 21 )
        in = ( const DiskGfxCell * )Com_GetBspLump( LUMP_CELLS, 44, &cellCount );
    else
        in = ( const DiskGfxCell * )Com_GetBspLump( LUMP_CELLS, sizeof( DiskGfxCell ), &cellCount );

    out = ( GfxCell * )Hunk_Alloc( sizeof( GfxCell ) * cellCount );

    s_world.cells = out;
    s_world.dpvsPlanes.cellCount = cellCount;
    s_world.cellBitsCount = 16 * ( ( cellCount + 127 ) >> 7 );

    for ( cellIndex = 0; cellIndex < cellCount; cellIndex++ )
    {
        Vec3Copy( in->mins, out->mins );
        Vec3Copy( in->maxs, out->maxs );

        out->aabbTree = &rgl.aabbTrees[in->aabbTreeIndex[trisType]];
        out->portals = ( GfxPortal * )NULL + in->firstPortal;
        out->portalCount = in->portalCount;

        cullGroupCount = in->cullGroupCount;
        out->cullGroups = cullGroupCount ? &rgl.cullGroupIndices[in->firstCullGroup] : NULL;
        out->cullGroupCount = cullGroupCount;

        out->reflectionProbeCount = 0;
        out->reflectionProbes = NULL;

        if ( bspVersion <= 14 )
        {
            in = ( const DiskGfxCell * )( ( const byte * )in + 52 );
        }
        else if ( bspVersion <= 21 )
        {
            in = ( const DiskGfxCell * )( ( const byte * )in + 44 );
        }
        else
        {
            out->reflectionProbeCount = in->reflectionProbeCount;
            if ( out->reflectionProbeCount )
            {
                out->reflectionProbes = ( byte * )Hunk_Alloc( in->reflectionProbeCount );
                memcpy( out->reflectionProbes, in->reflectionProbes, in->reflectionProbeCount );
            }
            else
            {
                out->reflectionProbes = ( byte * )Hunk_Alloc( 1 );
                out->reflectionProbeCount = 1;
                out->reflectionProbes[0] = 0;
            }

            in++;
        }

        out++;
    }
}

/* R_LoadPortals  0x00451b10 */
void R_LoadPortals()
{
    const DiskGfxPortal *in;
    unsigned int         portalCount;
    GfxPortal           *out;
    unsigned int         portalIndex;
    const cplane_t      *plane;
    int                  cellIndex;

    in  = ( const DiskGfxPortal * )Com_GetBspLump( LUMP_PORTALS, sizeof( DiskGfxPortal ), &portalCount );
    out = ( GfxPortal * )Hunk_Alloc( portalCount * sizeof( GfxPortal ) );

    Assert( s_world.cells );
    Assert( s_world.dpvsPlanes.planes );

    for ( portalIndex = 0; portalIndex < portalCount; portalIndex++ )
    {
        plane = &s_world.dpvsPlanes.planes[in[portalIndex].planeIndex];

        out[portalIndex].plane.coeffs[0] = plane->normal[0];
        out[portalIndex].plane.coeffs[1] = plane->normal[1];
        out[portalIndex].plane.coeffs[2] = plane->normal[2];
        out[portalIndex].plane.coeffs[3] = -plane->dist;

        out[portalIndex].plane.side[0] = Float_GetBits( &out[portalIndex].plane.coeffs[0] ) <= 0 ? 0 : 12;
        out[portalIndex].plane.side[1] = Float_GetBits( &out[portalIndex].plane.coeffs[1] ) <= 0 ? 4 : 16;
        out[portalIndex].plane.side[2] = Float_GetBits( &out[portalIndex].plane.coeffs[2] ) <= 0 ? 8 : 20;

        AssertIn( in[portalIndex].cellIndex, s_world.dpvsPlanes.cellCount );
        out[portalIndex].cell = &s_world.cells[in[portalIndex].cellIndex];

        Assert( rgl.portalVerts );
        out[portalIndex].vertices    = &rgl.portalVerts[in[portalIndex].firstPortalVertex];
        out[portalIndex].vertexCount = in[portalIndex].portalVertexCount;

        PerpendicularVector( plane->normal, out[portalIndex].hullAxis[0] );
        Vec3Cross( plane->normal, out[portalIndex].hullAxis[0], out[portalIndex].hullAxis[1] );
    }

    for ( cellIndex = 0; cellIndex < s_world.dpvsPlanes.cellCount; cellIndex++ )
    {
        if ( s_world.cells[cellIndex].portalCount )
            s_world.cells[cellIndex].portals = &out[( int )s_world.cells[cellIndex].portals / ( int )sizeof( GfxPortal )];
        else
            s_world.cells[cellIndex].portals = NULL;
    }
}

/* R_LoadCullGroups  0x00451d40 */
void R_LoadCullGroups( TrisType trisType )
{
    LumpType                lumpType;
    const DiskGfxCullGroup *in;
    unsigned int            cullGroupCount;
    GfxCullGroup           *out;
    unsigned int            cullGroupIndex;
    int                     axis;
    int                     surfaceCount;

    lumpType = trisType != TRIS_TYPE_LAYERED ? LUMP_UNLAYERED_CULLGROUPS : LUMP_CULLGROUPS;

    in  = ( const DiskGfxCullGroup * )Com_GetBspLump( lumpType, sizeof( DiskGfxCullGroup ), &cullGroupCount );
    out = ( GfxCullGroup * )Hunk_Alloc( cullGroupCount * sizeof( GfxCullGroup ) );

    s_world.dpvs.cullGroups = out;
    s_world.cullGroupCount  = cullGroupCount;

    for ( cullGroupIndex = 0; cullGroupIndex < cullGroupCount; cullGroupIndex++ )
    {
        for ( axis = 0; axis < 3; axis++ )
        {
            out[cullGroupIndex].mins[axis] = in[cullGroupIndex].mins[axis];
            out[cullGroupIndex].maxs[axis] = in[cullGroupIndex].maxs[axis];
        }

        surfaceCount = in[cullGroupIndex].surfaceCount;

        out[cullGroupIndex].startSurfIndex = surfaceCount ? in[cullGroupIndex].firstSurface : -1;
        out[cullGroupIndex].surfaceCount   = surfaceCount;
    }
}

/* R_LoadCullGroupIndices  0x00451e10 */
void R_LoadCullGroupIndices()
{
    const int   *in;
    unsigned int indexCount;
    int         *out;

    in  = ( const int * )Com_GetBspLump( LUMP_CULLGROUPINDICES, sizeof( int ), &indexCount );
    out = ( int * )Hunk_Alloc( indexCount * sizeof( int ) );

    rgl.cullGroupIndices = out;

    Assert( !indexCount || s_world.dpvs.cullGroups );

    Com_Memcpy( out, in, indexCount * sizeof( int ) );
}

/* R_SetParentAndCell_r  0x00451e90 */
void R_SetParentAndCell_r( mnode_load_t *node )
{
    int cellIndex;

    if ( node - rgl.nodes >= rgl.nodeCount )
        return;

    R_SetParentAndCell_r( &rgl.nodes[node->children[0]] );
    R_SetParentAndCell_r( &rgl.nodes[node->children[1]] );

    node->cellIndex = -2;

    cellIndex = rgl.nodes[node->children[0]].cellIndex;
    if ( cellIndex == rgl.nodes[node->children[1]].cellIndex )
        node->cellIndex = cellIndex;
}

/* R_CountNodes_r  0x00451f00 */
unsigned int R_CountNodes_r( mnode_load_t *node )
{
    if ( node->cellIndex != -2 )
        return 1;

    return R_CountNodes_r( &rgl.nodes[node->children[0]] ) + R_CountNodes_r( &rgl.nodes[node->children[1]] ) + 2;
}

/* R_SortNodes_r  0x00451f50 */
mnode_t *R_SortNodes_r( mnode_load_t *node, mnode_t *out )
{
    mnode_t *outRight;

    if ( node->cellIndex != -2 )
    {
        out->cellIndex = node->cellIndex + 1;
        Assert( out->cellIndex == node->cellIndex + 1 );

        return ( mnode_t * )&out->rightChildOffset;
    }

    out->cellIndex = s_world.dpvsPlanes.cellCount + node->planeIndex + 1;
    if ( out->cellIndex != s_world.dpvsPlanes.cellCount + node->planeIndex + 1 )
        Com_Error( ERR_DROP, "Max planes exceeded" );

    outRight = R_SortNodes_r( &rgl.nodes[node->children[0]], out + 1 );

    out->rightChildOffset = ( ushort * )outRight - ( ushort * )out;
    if ( out->rightChildOffset != ( ushort * )outRight - ( ushort * )out )
        Com_Error( ERR_DROP, "Max cells exceeded" );

    return R_SortNodes_r( &rgl.nodes[node->children[1]], outRight );
}

/* R_LoadNodesAndLeafs  0x00452030 */
void R_LoadNodesAndLeafs( unsigned int bspVersion )
{
    const dnode_t            *inNode;
    unsigned int              nodeCount;
    const DiskLeaf           *inLeaf;
    const DiskLeaf_Version14 *inLeaf_v14;
    unsigned int              leafCount;
    mnode_load_t             *out;
    unsigned int              nodeIndex;
    int                       childIndex;
    int                       nodeOrLeafIndex;
    unsigned int              leafIndex;
    mnode_t                  *out2;

    inNode = ( const dnode_t * )Com_GetBspLump( LUMP_NODES, sizeof( dnode_t ), &nodeCount );

    if ( bspVersion > 14 )
    {
        inLeaf     = ( const DiskLeaf * )Com_GetBspLump( LUMP_LEAFS, sizeof( DiskLeaf ), &leafCount );
        inLeaf_v14 = NULL;
    }
    else
    {
        inLeaf_v14 = ( const DiskLeaf_Version14 * )Com_GetBspLump( LUMP_LEAFS, sizeof( DiskLeaf_Version14 ), &leafCount );
        inLeaf     = NULL;
    }

    out = ( mnode_load_t * )Z_Malloc( ( nodeCount + leafCount ) * sizeof( mnode_load_t ) );

    rgl.nodes     = out;
    rgl.nodeCount = nodeCount;

    for ( nodeIndex = 0; nodeIndex < nodeCount; nodeIndex++ )
    {
        out->planeIndex = inNode->planeNum;

        for ( childIndex = 0; childIndex < 2; childIndex++ )
        {
            nodeOrLeafIndex = inNode->children[childIndex];
            if ( nodeOrLeafIndex < 0 )
                out->children[childIndex] = nodeCount - nodeOrLeafIndex - 1;
            else
                out->children[childIndex] = nodeOrLeafIndex;
        }

        inNode++;
        out++;
    }

    if ( bspVersion > 14 )
    {
        for ( leafIndex = 0; leafIndex < leafCount; leafIndex++ )
        {
            out->cellIndex = ( short )inLeaf->cellNum;
            Assert( out->cellIndex == inLeaf->cellNum );

            inLeaf++;
            out++;
        }
    }
    else
    {
        for ( leafIndex = 0; leafIndex < leafCount; leafIndex++ )
        {
            out->cellIndex = ( short )inLeaf_v14->cellNum;
            Assert( out->cellIndex == inLeaf_v14->cellNum );

            inLeaf_v14++;
            out++;
        }
    }

    R_SetParentAndCell_r( rgl.nodes );

    s_world.nodeCount = R_CountNodes_r( rgl.nodes );
    s_world.dpvsPlanes.nodes = ( ushort * )Hunk_Alloc( s_world.nodeCount * sizeof( mnode_load_t ) );

    out2 = R_SortNodes_r( rgl.nodes, ( mnode_t * )s_world.dpvsPlanes.nodes );
    Assert( reinterpret_cast< ushort * >( out2 ) - s_world.dpvsPlanes.nodes == s_world.nodeCount );

    Z_Free( rgl.nodes );
}

/* R_AllocPrimaryLightBuffers  0x00452280 */
void R_AllocPrimaryLightBuffers()
{
    unsigned int relevantPrimaryLightCount;

    Assert( s_world.sunPrimaryLightIndex == PRIMARY_LIGHT_SUN || s_world.sunPrimaryLightIndex == PRIMARY_LIGHT_NONE );

    relevantPrimaryLightCount = s_world.primaryLightCount - s_world.sunPrimaryLightIndex - 1;

    s_world.primaryLightEntityShadowVis = ( unsigned int * )Hunk_Alloc( ( ( ( relevantPrimaryLightCount << 12 ) + 31 ) >> 5 ) * sizeof( unsigned int ) );
    s_world.nonSunPrimaryLightForModelDynEnt = ( byte * )Hunk_Alloc( DynEnt_GetEntityCount( DYNENT_COLL_CLIENT_MODEL ) );
    s_world.primaryLightDynEntShadowVis[0] = ( unsigned int * )Hunk_Alloc( ( ( relevantPrimaryLightCount * DynEnt_GetEntityCount( DYNENT_COLL_CLIENT_MODEL ) + 31 ) >> 5 ) * sizeof( unsigned int ) );
    s_world.primaryLightDynEntShadowVis[1] = ( unsigned int * )Hunk_Alloc( ( ( relevantPrimaryLightCount * DynEnt_GetEntityCount( DYNENT_COLL_CLIENT_BRUSH ) + 31 ) >> 5 ) * sizeof( unsigned int ) );
}

/* R_LoadWorldRuntime  0x00452340 */
void R_LoadWorldRuntime()
{
    int          viewIndex;
    unsigned int drawType;

    for ( viewIndex = 0; viewIndex < SCENE_VIEW_COUNT; viewIndex++ )
    {
        s_world.dpvs.smodelVisDataCount  = ( ( s_world.dpvs.smodelCount + 127 ) >> 7 ) * 4;
        s_world.dpvs.surfaceVisDataCount = ( ( s_world.models[0].surfaceCount + 127 ) >> 7 ) * 4;

        s_world.dpvs.smodelVisData[viewIndex]  = s_world.dpvs.smodelCount ? ( byte * )Hunk_Alloc( s_world.dpvs.smodelCount ) : NULL;
        s_world.dpvs.surfaceVisData[viewIndex] = s_world.models[0].surfaceCount ? ( byte * )Hunk_Alloc( s_world.models[0].surfaceCount ) : NULL;

        for ( drawType = 0; drawType < DYNENT_DRAW_COUNT; drawType++ )
            s_world.dpvsDyn.dynEntVisData[drawType][viewIndex] = ( byte * )Hunk_Alloc( 32 * s_world.dpvsDyn.dynEntClientWordCount[drawType] );
    }

    s_world.dpvs.lodData = s_world.dpvs.smodelCount ? ( unsigned int * )Hunk_Alloc( 8 * s_world.dpvs.smodelVisDataCount ) : NULL;

    s_world.dpvs.staticSurfaceCount        = s_world.models[0].surfaceCount;
    s_world.dpvs.staticSurfaceCountNoDecal = s_world.models[0].surfaceCountNoDecal;

    s_world.dpvs.surfaceMaterials      = s_world.dpvs.staticSurfaceCount ? ( GfxDrawSurf * )Hunk_Alloc( 8 * s_world.dpvs.staticSurfaceCount ) : NULL;
    s_world.dpvs.surfaceCastsSunShadow = s_world.dpvs.staticSurfaceCount ? ( unsigned int * )Hunk_Alloc( 4 * s_world.dpvs.surfaceVisDataCount ) : NULL;

    s_world.cellCasterBits = s_world.dpvsPlanes.cellCount
                           ? ( unsigned int * )Hunk_Alloc( 4 * s_world.dpvsPlanes.cellCount * ( ( s_world.dpvsPlanes.cellCount + 31 ) >> 5 ) )
                           : NULL;
    s_world.dpvsPlanes.sceneEntCellBits = s_world.dpvsPlanes.cellCount ? ( unsigned int * )Hunk_Alloc( s_world.dpvsPlanes.cellCount << 10 ) : NULL;

    for ( drawType = 0; drawType < DYNENT_DRAW_COUNT; drawType++ )
        s_world.dpvsDyn.dynEntCellBits[drawType] = ( unsigned int * )Hunk_Alloc( 4 * s_world.dpvsPlanes.cellCount * s_world.dpvsDyn.dynEntClientWordCount[drawType] );

    s_world.sceneDynModel = ( GfxSceneDynModel * )Hunk_Alloc( s_world.dpvsDyn.dynEntClientCount[DYNENT_DRAW_MODEL] * sizeof( GfxSceneDynModel ) );
    s_world.sceneDynBrush = ( GfxSceneDynBrush * )Hunk_Alloc( s_world.dpvsDyn.dynEntClientCount[DYNENT_DRAW_BRUSH] * sizeof( GfxSceneDynBrush ) );

    R_AllocPrimaryLightBuffers();
}

/* R_SetStaticModelReflectionProbes  0x00452540 */
void R_SetStaticModelReflectionProbes()
{
    unsigned int smodelIndex;

    Assert( rgl.reflectionProbesLoaded );

    for ( smodelIndex = 0; smodelIndex < s_world.dpvs.smodelCount; smodelIndex++ )
        R_SetStaticModelReflectionProbe( &s_world, &s_world.dpvs.smodelInsts[smodelIndex], &s_world.dpvs.smodelDrawInsts[smodelIndex] );

    rgl.staticModelReflectionProbesLoaded = 1;
}

/* R_IncrementShadowGeometryCount  0x004525c0 */
void R_IncrementShadowGeometryCount( GfxWorld *world, unsigned int primaryLightIndex, unsigned int sortedSurfIndex )
{
    world->shadowGeom[primaryLightIndex].surfaceCount++;
}

/* R_AddAllProbesToAllCells  0x004525e0 */
void R_AddAllProbesToAllCells()
{
    int      cellIndex;
    GfxCell *cell;
    byte     reflectionProbeIndex;

    Assert( s_world.reflectionProbeCount > 0 );

    if ( s_world.reflectionProbeCount == 1 )
    {
        for ( cellIndex = 0; cellIndex < s_world.dpvsPlanes.cellCount; cellIndex++ )
        {
            cell = &s_world.cells[cellIndex];

            Assert( cell->reflectionProbeCount == 0 );
            Assert( cell->reflectionProbes == NULL );

            cell->reflectionProbeCount = 1;
            cell->reflectionProbes = ( byte * )Hunk_Alloc( 1 );
            cell->reflectionProbes[0] = 0;
        }
    }
    else
    {
        for ( cellIndex = 0; cellIndex < s_world.dpvsPlanes.cellCount; cellIndex++ )
        {
            cell = &s_world.cells[cellIndex];

            Assert( cell->reflectionProbeCount == 0 );
            Assert( cell->reflectionProbes == NULL );

            cell->reflectionProbeCount = s_world.reflectionProbeCount - 1;
            Assert( cell->reflectionProbeCount == s_world.reflectionProbeCount - 1 );

            cell->reflectionProbes = ( byte * )Hunk_Alloc( cell->reflectionProbeCount );

            for ( reflectionProbeIndex = 0; reflectionProbeIndex < s_world.reflectionProbeCount - 1; reflectionProbeIndex++ )
                cell->reflectionProbes[reflectionProbeIndex] = reflectionProbeIndex + 1;
        }
    }
}

/* R_ForEachPrimaryLightAffectingSurface  0x004527a0 */
void R_ForEachPrimaryLightAffectingSurface( GfxWorld *world, const GfxSurface *surface, unsigned int sortedSurfIndex, void (*Callback)( GfxWorld *, unsigned int, unsigned int ) )
{
    vec3_t                 boxMidPoint;
    vec3_t                 boxHalfSize;
    unsigned int           primaryLightIndex;
    const ComPrimaryLight *light;

    if ( surface->material->info.gameFlags & 2 )
    {
        Callback( world, surface->primaryLightIndex, sortedSurfIndex );
        return;
    }

    Vec3Avg( surface->bounds[0], surface->bounds[1], boxMidPoint );
    Vec3Sub( boxMidPoint, surface->bounds[0], boxHalfSize );

    boxHalfSize[0] += 1.0f;
    boxHalfSize[1] += 1.0f;
    boxHalfSize[2] += 1.0f;

    for ( primaryLightIndex = world->sunPrimaryLightIndex + 1; primaryLightIndex < world->primaryLightCount; primaryLightIndex++ )
    {
        light = Com_GetPrimaryLight( primaryLightIndex );

        if ( Com_CullBoxFromPrimaryLight( light, boxMidPoint, boxHalfSize ) )
            continue;

        if ( R_CullBoxFromLightRegion( &s_world.lightRegion[primaryLightIndex], light->origin, boxMidPoint, boxHalfSize ) )
            continue;

        Callback( world, primaryLightIndex, sortedSurfIndex );
    }
}

/* R_BuildNoDecalAabbTree_r  0x00452ed0 */
unsigned int R_BuildNoDecalAabbTree_r( GfxAabbTree *tree, unsigned int startSurfIndex )
{
    GfxAabbTree  *children;
    ushort        childIter;
    const ushort *srcIndices;
    ushort        surfIter;
    ushort        surfIndex;

    tree->startSurfIndexNoDecal = checked_cast< ushort >( startSurfIndex );

    if ( tree->childCount )
    {
        children = ( GfxAabbTree * )( ( byte * )tree + tree->childrenOffset );

        for ( childIter = 0; childIter < tree->childCount; childIter++ )
            startSurfIndex = R_BuildNoDecalAabbTree_r( &children[childIter], startSurfIndex );
    }
    else
    {
        srcIndices = &s_world.dpvs.sortedSurfIndex[tree->startSurfIndex];

        for ( surfIter = 0; surfIter < tree->surfaceCount; surfIter++ )
        {
            surfIndex = srcIndices[surfIter];
            if ( !( s_world.dpvs.surfaces[surfIndex].flags & 2 ) )
                s_world.dpvs.sortedSurfIndex[startSurfIndex++] = surfIndex;
        }
    }

    tree->surfaceCountNoDecal = checked_cast< ushort >( startSurfIndex - tree->startSurfIndexNoDecal );

    return startSurfIndex;
}

/* R_BuildNoDecalSubModels  0x00452fd0 */
void R_BuildNoDecalSubModels()
{
    int            modelIndex;
    GfxBrushModel *model;
    unsigned int   modelSurfIndexBegin;
    unsigned int   modelSurfIndexEnd;
    unsigned int   surfIter;
    unsigned int   surfIndex;
    unsigned int   startSurfIndex;
    int            cellIter;

    for ( modelIndex = 0; modelIndex < s_world.modelCount; modelIndex++ )
    {
        model = &s_world.models[modelIndex];

        modelSurfIndexBegin = model->startSurfIndex;
        modelSurfIndexEnd   = modelSurfIndexBegin + model->surfaceCount;

        model->surfaceCountNoDecal = 0;

        for ( surfIter = 0; surfIter < model->surfaceCount; surfIter++ )
        {
            surfIndex = model->startSurfIndex + surfIter;

            if ( R_IsSurfaceDecalLayer( surfIndex, modelSurfIndexBegin, modelSurfIndexEnd ) )
                s_world.dpvs.surfaces[surfIndex].flags |= 2;
            else
                model->surfaceCountNoDecal++;
        }
    }

    startSurfIndex = s_world.models[0].surfaceCount;

    for ( cellIter = 0; cellIter < s_world.dpvsPlanes.cellCount; cellIter++ )
        startSurfIndex = R_BuildNoDecalAabbTree_r( s_world.cells[cellIter].aabbTree, startSurfIndex );

    SanityCheckCmp( s_world.models[0].surfaceCountNoDecal, ==, startSurfIndex - s_world.models[0].surfaceCount );
}

/* R_ForEachShadowCastingSurfaceOnEachLight  0x00453100 */
void R_ForEachShadowCastingSurfaceOnEachLight( void (*Callback)( GfxWorld *world, unsigned int primaryLightIndex, unsigned int sortedSurfIndex ) )
{
    unsigned int sortedSurfIndex;

    SanityCheck( s_world.shadowGeom );
    SanityCheck( s_world.lightRegion );

    for ( sortedSurfIndex = 0; sortedSurfIndex < s_world.models[0].surfaceCount; sortedSurfIndex++ )
    {
        if ( s_world.dpvs.surfaces[sortedSurfIndex].material->info.gameFlags & 0x40 )
            R_ForEachPrimaryLightAffectingSurface( &s_world, &s_world.dpvs.surfaces[sortedSurfIndex], sortedSurfIndex, Callback );
    }
}

/* R_AddShadowSurfaceToPrimaryLight  0x004531a0 */
void R_AddShadowSurfaceToPrimaryLight( GfxWorld *world, unsigned int primaryLightIndex, unsigned int sortedSurfIndex )
{
    GfxShadowGeometry *shadowGeom;

    shadowGeom = &world->shadowGeom[primaryLightIndex];

    if ( shadowGeom->sortedSurfIndex )
        shadowGeom->sortedSurfIndex[shadowGeom->surfaceCount++] = checked_cast< ushort >( sortedSurfIndex );
}

static void R_AllocShadowGeometryArrayMemory()
{
    unsigned int       primaryLightIndex;
    GfxShadowGeometry *shadowGeom;

    for ( primaryLightIndex = 0; primaryLightIndex < s_world.primaryLightCount; primaryLightIndex++ )
    {
        shadowGeom = &s_world.shadowGeom[primaryLightIndex];

        if ( shadowGeom->surfaceCount )
        {
            shadowGeom->sortedSurfIndex = ( ushort * )Hunk_Alloc( shadowGeom->surfaceCount * sizeof( ushort ) );
            shadowGeom->surfaceCount = 0;
        }

        if ( shadowGeom->smodelCount )
        {
            shadowGeom->smodelIndex = ( ushort * )Hunk_Alloc( shadowGeom->smodelCount * sizeof( ushort ) );
            shadowGeom->smodelCount = 0;
        }
    }
}

/* R_InitShadowGeometryArrays  0x00453810 */
void R_InitShadowGeometryArrays()
{
    unsigned int            smodelIndex;
    GfxStaticModelDrawInst *smodelDrawInst;
    GfxShadowGeometry      *shadowGeom;

    SanityCheck( s_world.shadowGeom );

    R_ForEachShadowCastingSurfaceOnEachLight( R_IncrementShadowGeometryCount );

    s_world.shadowGeom[PRIMARY_LIGHT_NONE].surfaceCount = 0;
    s_world.shadowGeom[s_world.sunPrimaryLightIndex].surfaceCount = 0;

    R_AllocShadowGeometryArrayMemory();

    R_ForEachShadowCastingSurfaceOnEachLight( R_AddShadowSurfaceToPrimaryLight );

    for ( smodelIndex = 0; smodelIndex < s_world.dpvs.smodelCount; smodelIndex++ )
    {
        smodelDrawInst = &s_world.dpvs.smodelDrawInsts[smodelIndex];

        AssertIn( smodelDrawInst->primaryLightIndex, s_world.primaryLightCount );

        shadowGeom = &s_world.shadowGeom[smodelDrawInst->primaryLightIndex];
        if ( shadowGeom->smodelIndex )
        {
            shadowGeom->smodelIndex[shadowGeom->smodelCount] = smodelIndex;
            SanityCheckCmp( shadowGeom->smodelIndex[shadowGeom->smodelCount], ==, smodelIndex );
            shadowGeom->smodelCount++;
        }
    }
}

/* R_LoadLightGridPoints_Version15  0x00454dd0 */
void R_LoadLightGridPoints_Version15( unsigned int bspVersion )
{
    byte                               needsTraceSwizzle[2][8] = { { 0, 4, 2, 6, 1, 5, 3, 7 }, { 0, 2, 4, 6, 1, 3, 5, 7 } };
    const GfxLightGridEntry_Version15 *diskEntries;
    unsigned int                       entryCount;
    const DiskGfxCell                 *diskCells;
    const DiskGfxCell_Version14       *diskCellsV14;
    unsigned int                       diskCellCount;
    unsigned int                       diskCellIndex;
    vec3_t                             worldMins;
    vec3_t                             worldMaxs;
    vec3_t                             worldPos;
    AnnotatedLightGridPoint           *points;
    unsigned int                      *defaultScore;
    unsigned int                       entryIndex;
    unsigned int                       dstEntryIndex;
    unsigned int                       bestDefaultScore;
    unsigned int                       defaultColorsIndex;
    unsigned int                       colorsIndex;
    GfxLightGridColors                 swapColors;
    byte                               needsTrace;
    unsigned int                       cornerIndex;
    unsigned int                       rowCount;

    diskEntries = ( const GfxLightGridEntry_Version15 * )Com_GetBspLump( LUMP_LIGHTGRIDENTRIES, sizeof( GfxLightGridEntry_Version15 ), &entryCount );
    if ( !entryCount )
    {
        R_InitEmptyLightGrid();
        return;
    }

    if ( bspVersion > 14 )
    {
        diskCells = ( const DiskGfxCell * )Com_GetBspLump( LUMP_CELLS, sizeof( DiskGfxCell ), &diskCellCount );
        ClearBounds( worldMins, worldMaxs );
        for ( diskCellIndex = 0; diskCellIndex < diskCellCount; diskCellIndex++ )
            ExpandBounds( diskCells[diskCellIndex].mins, diskCells[diskCellIndex].maxs, worldMins, worldMaxs );
    }
    else
    {
        diskCellsV14 = ( const DiskGfxCell_Version14 * )Com_GetBspLump( LUMP_CELLS, sizeof( DiskGfxCell_Version14 ), &diskCellCount );
        ClearBounds( worldMins, worldMaxs );
        for ( diskCellIndex = 0; diskCellIndex < diskCellCount; diskCellIndex++ )
            ExpandBounds( diskCellsV14[diskCellIndex].mins, diskCellsV14[diskCellIndex].maxs, worldMins, worldMaxs );
    }

    if ( !diskCellCount )
    {
        worldMins[0] = -131072.0f;
        worldMins[1] = -131072.0f;
        worldMins[2] = -131072.0f;
        worldMaxs[0] = 131072.0f;
        worldMaxs[1] = 131072.0f;
        worldMaxs[2] = 131072.0f;
    }

    s_world.lightGrid.sunPrimaryLightIndex = s_world.sunPrimaryLightIndex;

    s_world.lightGrid.mins[0] = 0xffff;
    s_world.lightGrid.mins[1] = 0xffff;
    s_world.lightGrid.mins[2] = 0xffff;
    s_world.lightGrid.maxs[0] = 0;
    s_world.lightGrid.maxs[1] = 0;
    s_world.lightGrid.maxs[2] = 0;

    points       = ( AnnotatedLightGridPoint * )Hunk_AllocateTempMemory( entryCount * sizeof( AnnotatedLightGridPoint ) );
    defaultScore = ( unsigned int * )Hunk_AllocateTempMemory( s_world.lightGrid.colorCount * sizeof( unsigned int ) );
    memset( defaultScore, 0, s_world.lightGrid.colorCount * sizeof( unsigned int ) );

    dstEntryIndex = 0;

    for ( entryIndex = 0; entryIndex < entryCount; entryIndex++ )
    {
        if ( entryIndex
          && diskEntries[entryIndex].xyzHighBits == diskEntries[entryIndex - 1].xyzHighBits
          && !( ( diskEntries[entryIndex - 1].xyzLowBitsAndPrimaryVis ^ diskEntries[entryIndex].xyzLowBitsAndPrimaryVis ) & ~1 ) )
            continue;

        points[dstEntryIndex].entry.colorsIndex       = diskEntries[entryIndex].colorsIndex;
        points[dstEntryIndex].entry.primaryLightIndex = ( diskEntries[entryIndex].xyzLowBitsAndPrimaryVis & 1 ) ? s_world.lightGrid.sunPrimaryLightIndex : 0;
        points[dstEntryIndex].entry.needsTrace        = diskEntries[entryIndex].needsTrace;

        points[dstEntryIndex].pos[0] = ( ( diskEntries[entryIndex].xyzHighBits >> 19 ) & 0x1ffc ) | ( diskEntries[entryIndex].xyzLowBitsAndPrimaryVis >> 6 );
        points[dstEntryIndex].pos[1] = ( ( diskEntries[entryIndex].xyzHighBits >> 8 ) & 0x1ffc ) | ( ( diskEntries[entryIndex].xyzLowBitsAndPrimaryVis >> 4 ) & 3 );
        points[dstEntryIndex].pos[2] = ( ( diskEntries[entryIndex].xyzHighBits << 2 ) & 0xffc ) | ( ( diskEntries[entryIndex].xyzLowBitsAndPrimaryVis >> 2 ) & 3 );

        worldPos[0] = ( float )( ( points[dstEntryIndex].pos[0] - 4096 ) * 32 );
        worldPos[1] = ( float )( ( points[dstEntryIndex].pos[1] - 4096 ) * 32 );
        worldPos[2] = ( float )( ( points[dstEntryIndex].pos[2] - 2048 ) * 64 );

        if ( !PointInBounds( worldPos, worldMins, worldMaxs ) )
            continue;

        if ( s_world.lightGrid.mins[0] > points[dstEntryIndex].pos[0] )
            s_world.lightGrid.mins[0] = points[dstEntryIndex].pos[0];
        if ( s_world.lightGrid.maxs[0] < points[dstEntryIndex].pos[0] )
            s_world.lightGrid.maxs[0] = points[dstEntryIndex].pos[0];
        if ( s_world.lightGrid.mins[1] > points[dstEntryIndex].pos[1] )
            s_world.lightGrid.mins[1] = points[dstEntryIndex].pos[1];
        if ( s_world.lightGrid.maxs[1] < points[dstEntryIndex].pos[1] )
            s_world.lightGrid.maxs[1] = points[dstEntryIndex].pos[1];
        if ( s_world.lightGrid.mins[2] > points[dstEntryIndex].pos[2] )
            s_world.lightGrid.mins[2] = points[dstEntryIndex].pos[2];
        if ( s_world.lightGrid.maxs[2] < points[dstEntryIndex].pos[2] )
            s_world.lightGrid.maxs[2] = points[dstEntryIndex].pos[2];

        if ( points[dstEntryIndex].entry.primaryLightIndex == s_world.lightGrid.sunPrimaryLightIndex )
            defaultScore[points[dstEntryIndex].entry.colorsIndex]++;

        dstEntryIndex++;
    }

    entryCount = dstEntryIndex;

    if ( !entryCount )
    {
        Hunk_FreeTempMemory( defaultScore );
        Hunk_FreeTempMemory( points );
        R_InitEmptyLightGrid();
        return;
    }

    bestDefaultScore   = 0;
    defaultColorsIndex = 0;

    for ( colorsIndex = 0; colorsIndex < s_world.lightGrid.colorCount; colorsIndex++ )
    {
        if ( bestDefaultScore < defaultScore[colorsIndex] )
        {
            bestDefaultScore   = defaultScore[colorsIndex];
            defaultColorsIndex = colorsIndex;
        }
    }

    swapColors = s_world.lightGrid.colors[defaultColorsIndex];
    s_world.lightGrid.colors[defaultColorsIndex] = s_world.lightGrid.colors[0];
    s_world.lightGrid.colors[0] = swapColors;

    for ( entryIndex = 0; entryIndex < entryCount; entryIndex++ )
    {
        if ( !points[entryIndex].entry.colorsIndex )
            points[entryIndex].entry.colorsIndex = defaultColorsIndex;
        else if ( points[entryIndex].entry.colorsIndex == defaultColorsIndex )
            points[entryIndex].entry.colorsIndex = 0;
    }

    Hunk_FreeTempMemory( defaultScore );

    if ( s_world.lightGrid.maxs[1] - s_world.lightGrid.mins[1] < s_world.lightGrid.maxs[0] - s_world.lightGrid.mins[0] )
    {
        s_world.lightGrid.rowAxis = 1;
        s_world.lightGrid.colAxis = 0;
    }
    else
    {
        s_world.lightGrid.rowAxis = 0;
        s_world.lightGrid.colAxis = 1;
    }

    Sort_VC8( points, points + entryCount, R_AnnotatedLightGridPointSortsBefore );

    for ( entryIndex = 0; entryIndex < entryCount; entryIndex++ )
    {
        if ( !points[entryIndex].entry.needsTrace )
            continue;

        needsTrace = 0;
        for ( cornerIndex = 0; cornerIndex < 8; cornerIndex++ )
        {
            if ( points[entryIndex].entry.needsTrace & ( 1 << cornerIndex ) )
                needsTrace |= 1 << needsTraceSwizzle[s_world.lightGrid.rowAxis][cornerIndex];
        }
        points[entryIndex].entry.needsTrace = needsTrace;
    }

    rowCount = s_world.lightGrid.maxs[s_world.lightGrid.rowAxis] - s_world.lightGrid.mins[s_world.lightGrid.rowAxis] + 1;

    s_world.lightGrid.rowDataStart = ( ushort * )Hunk_Alloc( rowCount * sizeof( ushort ) );
    memset( s_world.lightGrid.rowDataStart, 0xff, rowCount * sizeof( ushort ) );

    s_world.lightGrid.rawRowData     = ( byte * )Hunk_Alloc( 0x40000 );
    s_world.lightGrid.rawRowDataSize = 0;

    s_world.lightGrid.entries    = ( GfxLightGridEntry * )Hunk_Alloc( 8 * entryCount );
    s_world.lightGrid.entryCount = 0;

    if ( !R_EncodeLightGrid_Version15( points, entryCount ) )
    {
        s_world.lightGrid.entryCount = 0;
        s_world.lightGrid.mins[0] = 0;
        s_world.lightGrid.mins[1] = 0;
        s_world.lightGrid.mins[2] = 0;
        s_world.lightGrid.maxs[0] = 0;
        s_world.lightGrid.maxs[1] = 0;
        s_world.lightGrid.maxs[2] = 0;
    }

    Hunk_FreeTempMemory( points );
}

/* R_SortSurfaces  0x00455450 */
void R_SortSurfaces()
{
    int         surfaceCount;
    int         surfIndex;
    GfxSurface *surface;
    int         origSurfIndex;

    Assertx( (s_world.modelCount > 0), "(s_world.modelCount) = %i", s_world.modelCount );
    Assertx( (s_world.models[0].startSurfIndex == 0), "(s_world.models[0].startSurfIndex) = %i", s_world.models[0].startSurfIndex );

    surfaceCount = s_world.models[0].surfaceCount;

    if ( surfaceCount )
        s_world.dpvs.sortedSurfIndex = ( ushort * )Hunk_Alloc( 4 * surfaceCount );
    else
        s_world.dpvs.sortedSurfIndex = NULL;

    for ( surfIndex = 0; surfIndex < surfaceCount; surfIndex++ )
    {
        surface = &s_world.dpvs.surfaces[surfIndex];

        s_world.dpvs.sortedSurfIndex[surfIndex] = surface->tris.vertexCount;
        surface->tris.vertexCount = surfIndex;
        Assert( surface->tris.vertexCount == surfIndex );
    }

    Sort_VC8( s_world.dpvs.surfaces, s_world.dpvs.surfaces + surfaceCount, R_CompareSurfaces );

    for ( surfIndex = 0; surfIndex < surfaceCount; surfIndex++ )
    {
        origSurfIndex = s_world.dpvs.surfaces[surfIndex].tris.vertexCount;

        s_world.dpvs.surfaces[surfIndex].tris.vertexCount = s_world.dpvs.sortedSurfIndex[origSurfIndex];
        s_world.dpvs.sortedSurfIndex[origSurfIndex] = surfIndex;
        Assert( s_world.dpvs.sortedSurfIndex[origSurfIndex] == surfIndex );
    }

    surfaceCount = s_world.models[0].surfaceCount;

    surfIndex = 0;
    s_world.dpvs.litSurfsBegin = surfIndex;

    for ( ; surfIndex < surfaceCount; surfIndex++ )
    {
        if ( !s_world.dpvs.surfaces[surfIndex].material->techniqueSet )
            break;
        if ( !Material_GetTechnique( s_world.dpvs.surfaces[surfIndex].material, TECHNIQUE_LIT_BEGIN ) )
            break;
        if ( s_world.dpvs.surfaces[surfIndex].material->info.sortKey >= SORTKEY_DECAL )
            break;
    }

    s_world.dpvs.litSurfsEnd     = surfIndex;
    s_world.dpvs.decalSurfsBegin = surfIndex;

    for ( ; surfIndex < surfaceCount; surfIndex++ )
    {
        if ( !s_world.dpvs.surfaces[surfIndex].material->techniqueSet )
            break;
        if ( !Material_GetTechnique( s_world.dpvs.surfaces[surfIndex].material, TECHNIQUE_LIT_BEGIN ) )
            break;
        Assert( s_world.dpvs.surfaces[surfIndex].material->info.sortKey >= SORTKEY_DECAL );
    }

    s_world.dpvs.decalSurfsEnd      = surfIndex;
    s_world.dpvs.emissiveSurfsBegin = surfIndex;

    for ( ; surfIndex < surfaceCount; surfIndex++ )
    {
        if ( !s_world.dpvs.surfaces[surfIndex].material->techniqueSet )
            break;
        if ( !Material_GetTechnique( s_world.dpvs.surfaces[surfIndex].material, TECHNIQUE_EMISSIVE ) )
            break;
    }

    s_world.dpvs.emissiveSurfsEnd = surfIndex;
}

/* R_PostLoadEntities  0x00455860 */
void R_PostLoadEntities()
{
    GfxStaticModelCombinedInst *smodelCombinedInsts;
    unsigned int                smodelIndex;
    int                         cellIndex;

    Assert( rgl.staticModelReflectionProbesLoaded );

    smodelCombinedInsts = ( GfxStaticModelCombinedInst * )Z_Malloc( s_world.dpvs.smodelCount * sizeof( GfxStaticModelCombinedInst ) );

    for ( smodelIndex = 0; smodelIndex < s_world.dpvs.smodelCount; smodelIndex++ )
    {
        smodelCombinedInsts[smodelIndex].smodelDrawInst = s_world.dpvs.smodelDrawInsts[smodelIndex];
        smodelCombinedInsts[smodelIndex].smodelInst     = s_world.dpvs.smodelInsts[smodelIndex];
    }

    Sort_VC8( smodelCombinedInsts, smodelCombinedInsts + s_world.dpvs.smodelCount, R_StaticModelCompare );

    for ( smodelIndex = 0; smodelIndex < s_world.dpvs.smodelCount; smodelIndex++ )
    {
        s_world.dpvs.smodelDrawInsts[smodelIndex] = smodelCombinedInsts[smodelIndex].smodelDrawInst;
        s_world.dpvs.smodelInsts[smodelIndex]     = smodelCombinedInsts[smodelIndex].smodelInst;
    }

    Z_Free( smodelCombinedInsts );

    Assert( s_world.dpvsPlanes.nodes );

    for ( smodelIndex = 0; smodelIndex < s_world.dpvs.smodelCount; smodelIndex++ )
    {
        R_FilterStaticModelIntoCells_r( &s_world, ( mnode_t * )s_world.dpvsPlanes.nodes, &s_world.dpvs.smodelInsts[smodelIndex],
                                        s_world.dpvs.smodelInsts[smodelIndex].mins, s_world.dpvs.smodelInsts[smodelIndex].maxs );
    }

    for ( cellIndex = 0; cellIndex < s_world.dpvsPlanes.cellCount; cellIndex++ )
        R_AllocStaticModels( s_world.cells[cellIndex].aabbTree );

    for ( cellIndex = 0; cellIndex < s_world.dpvsPlanes.cellCount; cellIndex++ )
        R_SortGfxAabbTree( &s_world, s_world.cells[cellIndex].aabbTree );

    Hunk_ClearTempMemory();

    for ( cellIndex = 0; cellIndex < s_world.dpvsPlanes.cellCount; cellIndex++ )
        R_FixupGfxAabbTrees( &s_world.cells[cellIndex] );
}

static TrisType R_ChooseTrisContextType()
{
    if ( Com_GetBspVersion() <= 18 )
        return TRIS_TYPE_LAYERED;

    return Com_BspHasLump( LUMP_UNLAYERED_TRIANGLES ) ? TRIS_TYPE_SIMPLE : TRIS_TYPE_LAYERED;
}

static void R_LoadMaterials( GfxBspLoad *load )
{
    load->diskMaterials = ( const dmaterial_t * )Com_GetBspLump( LUMP_MATERIALS, sizeof( dmaterial_t ), &load->materialCount );
}

static void R_SetUpSunLight( const float *sunColor, const float *sunDirection, GfxLight *light )
{
    memset( light, 0, sizeof( GfxLight ) );

    light->type = GFX_LIGHT_TYPE_DIR;
    Vec3Copy( sunDirection, light->dir );
    Vec3Copy( sunColor, light->color );
}

static void R_InterpretSunLightParseParamsIntoLights( const SunLightParseParams *sunParse, GfxLight *sunLight )
{
    vec3_t sunDirection;
    float  sunScale;
    float  scale;
    vec3_t sunColor;

    AngleVectors( sunParse->angles, sunDirection, NULL, NULL );

    sunScale = sunParse->sunLight - sunParse->ambientScale;
    scale    = ( 1.0f - sunParse->diffuseFraction ) * sunScale;
    Vec3Scale( sunParse->sunColor, scale, sunColor );

    if ( sunLight )
        R_SetUpSunLight( sunColor, sunDirection, sunLight );
}

static void R_LoadSunSettings()
{
    unsigned int size;
    const char  *text;

    text = ( const char * )Com_GetBspLump( LUMP_ENTITIES, 1, &size );
    R_ParseSunLight( &s_world.sunParse, text );

    s_world.sunLight = ( GfxLight * )Hunk_Alloc( sizeof( GfxLight ) );
    R_InterpretSunLightParseParamsIntoLights( &s_world.sunParse, s_world.sunLight );
}

static void R_LoadLightGridRowData()
{
    const void *rawData;

    rawData = Com_GetBspLump( LUMP_LIGHTGRIDROWS, 1, &s_world.lightGrid.rawRowDataSize );

    if ( s_world.lightGrid.rawRowDataSize )
    {
        s_world.lightGrid.rawRowData = ( byte * )Hunk_Alloc( s_world.lightGrid.rawRowDataSize );
        Com_Memcpy( s_world.lightGrid.rawRowData, rawData, s_world.lightGrid.rawRowDataSize );
    }
    else
    {
        s_world.lightGrid.rawRowData = NULL;
    }
}

static void R_AllocShadowGeometryHeaderMemory()
{
    SanityCheck( s_world.shadowGeom == NULL );

    s_world.shadowGeom = ( GfxShadowGeometry * )Hunk_Alloc( s_world.primaryLightCount * sizeof( GfxShadowGeometry ) );
}

static void R_LoadPortalVerts()
{
    const vec3_t *in;
    unsigned int  vertCount;

    in = ( const vec3_t * )Com_GetBspLump( LUMP_PORTALVERTS, sizeof( vec3_t ), &vertCount );

    rgl.portalVerts = ( vec3_t * )Hunk_Alloc( vertCount * sizeof( vec3_t ) );
    Com_Memcpy( rgl.portalVerts, in, vertCount * sizeof( vec3_t ) );
}

static void R_CreateDefaultProbes()
{
    s_world.reflectionProbeCount    = 1;
    s_world.reflectionProbes        = ( GfxReflectionProbe * )Hunk_Alloc( sizeof( GfxReflectionProbe ) );
    s_world.reflectionProbeTextures = ( GfxTexture * )Hunk_Alloc( 4 );

    R_CreateDefaultProbe();

    rgl.reflectionProbesLoaded = 1;
}

/* R_LoadWorldInternal  0x00455a90 */
GfxWorld *R_LoadWorldInternal( const char *name )
{
    char         baseName[64];
    unsigned int drawType;

    memset( &s_world, 0, sizeof( s_world ) );
    memset( &rgl, 0, sizeof( rgl ) );

    rgl.load.trisType   = R_ChooseTrisContextType();
    rgl.load.bspVersion = Com_GetBspVersion();

    s_world.name = ( const char * )Hunk_Alloc( strlen( name ) + 1 );
    strcpy( ( char * )s_world.name, name );

    I_strncpyz( baseName, Com_GetFilenameSubString( s_world.name ), sizeof( baseName ) );
    Com_StripExtension( baseName, baseName );

    s_world.baseName = ( const char * )Hunk_Alloc( strlen( baseName ) + 1 );
    strcpy( ( char * )s_world.baseName, baseName );

    s_world.dpvsPlanes.planes = CM_GetPlanes();
    s_world.planeCount        = CM_GetPlaneCount();

    for ( drawType = 0; drawType < DYNENT_DRAW_COUNT; drawType++ )
    {
        s_world.dpvsDyn.dynEntClientCount[drawType]     = DynEnt_GetEntityCount( ( DynEntityCollType )drawType );
        s_world.dpvsDyn.dynEntClientWordCount[drawType] = ( s_world.dpvsDyn.dynEntClientCount[drawType] + 31 ) >> 5;
    }

    R_LoadMaterials( &rgl.load );

    R_LoadSunSettings();
    R_LoadPrimaryLights( rgl.load.bspVersion );
    R_LoadLightRegions();
    R_LoadLightmaps( &rgl.load );

    if ( rgl.load.bspVersion > 15 )
    {
        R_LoadLightGridColors( rgl.load.bspVersion );
        R_LoadLightGridRowData();
        R_LoadLightGridEntries();
        R_LoadLightGridHeader();
    }
    else
    {
        R_LoadLightGridColors( rgl.load.bspVersion );
        R_LoadLightGridPoints_Version15( rgl.load.bspVersion );
    }

    R_AllocShadowGeometryHeaderMemory();

    R_LoadSubmodels( rgl.load.trisType );
    R_LoadSurfaces( &rgl.load );
    R_LoadCullGroups( rgl.load.trisType );
    R_LoadCullGroupIndices();
    R_LoadPortalVerts();
    R_LoadAabbTrees( rgl.load.trisType );
    R_LoadCells( rgl.load.bspVersion, rgl.load.trisType );
    R_LoadPortals();
    R_LoadNodesAndLeafs( rgl.load.bspVersion );

    Material_Sort();
    R_SortSurfaces();
    R_BuildNoDecalSubModels();

    R_LoadEntities( rgl.load.bspVersion );

    if ( rgl.load.bspVersion > 7 )
        R_LoadReflectionProbes( rgl.load.bspVersion );
    else
        R_CreateDefaultProbes();

    if ( rgl.load.bspVersion <= 21 )
        R_AddAllProbesToAllCells();

    R_SetStaticModelReflectionProbes();
    R_PostLoadEntities();
    R_InitShadowGeometryArrays();

    R_LoadSun( name, &s_world.sun );
    R_RegisterOutdoorImage( &s_world, rgl.load.outdoorMins, rgl.load.outdoorMaxs );

    R_LoadWorldRuntime();
    R_AssignSModelCacheResources( &s_world );

    memset( &rgl, 0, sizeof( rgl ) );

    return &s_world;
}
