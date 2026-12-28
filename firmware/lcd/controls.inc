/* Fixed centers in 480x480 panel coordinates. Use the same positions for
 * the painted row and the actual LVGL objects, including transient overlays. */
enum {
    PL_LEFT=159, PL_MID=240, PL_RIGHT=321,
    PL_ROW=383, PL_ACTION=PL_ROW+12, PL_RADIUS=39, PL_SOLO=400,
    PL_POUR_ROW=PL_ROW+22, PL_POUR_ACTION=PL_ACTION+22
};
static void pl_place_back(lv_obj_t *o,int x,int y){
    lv_obj_align(o,LV_ALIGN_TOP_LEFT,x-34,y-34);
}
static void pl_move_solo(lv_obj_t *o){pl_place_back(o,PL_MID,PL_SOLO);}
static void pl_move_pour(lv_obj_t *o){pl_place_back(o,PL_LEFT,PL_POUR_ROW);}

/* Paint the border first. The pressed color never reaches the outer pixels. */
static void pl_disc(int x,int y,int r,uint32_t fill,uint32_t border,int width){
    md_disc(x,y,2*r,border,false);
    md_disc(x,y,2*(r-width),fill,false);
}

/* A list may gain an action while it is already visible.
 * A hidden center action must never intercept the newly centered back key. */
typedef struct {lv_obj_t *back,*mid,*right;} pl_controls_t;
static void pl_sync_keys(pl_controls_t keys,bool back,bool mid,bool right){
    if(!keys.back)return;
    vis(keys.mid,mid);
    vis(keys.right,right);
    vis(keys.back,back);
    if(back&&!mid&&!right)pl_move_solo(keys.back);
    else pl_place_back(keys.back,PL_LEFT,PL_ROW);
}
