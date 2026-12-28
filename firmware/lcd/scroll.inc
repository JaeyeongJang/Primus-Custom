/* Pixel offsets, in display coordinates. The source rows remain Naoken's hidden
 * labels. A moving viewport can show a partial row at each end. */
static void pl_index_open(int index);
static int pl_index_count(void);
static int gl_top(void){return cur==M_PLSET?112:cur==M_DIAG?131:114;}
static int gl_step(void){return cur==M_PLSET?53:GL_H;}
static int gl_height(void){return gl_step()*GL_N;}
static int gl_limit(void){return gl_n>GL_N?(gl_n-GL_N)*gl_step():0;}
static int gl_clamp(int v){return v<0?0:v>gl_limit()?gl_limit():v;}
static void gl_rows(void){
    if(cur==M_PLSET){gl_n=pl_index_count();gl[cur].offset=gl_clamp(gl[cur].offset);return;}
    lv_obj_t *b=gl[cur].box;
    int count=lv_obj_get_child_count(b);
    gl_n=0;
    for(int i=0;i<count;i++)
        if(!lv_obj_has_flag(lv_obj_get_child(b,i),LV_OBJ_FLAG_HIDDEN))gl_n++;
    gl[cur].offset=gl_clamp(gl[cur].offset);
    memset(gl_r,0,sizeof gl_r);
    int k=-gl[cur].offset/gl_step();
    for(int i=0;i<count && k<=GL_N;i++){
        lv_obj_t *r=lv_obj_get_child(b,i);
        if(lv_obj_has_flag(r,LV_OBJ_FLAG_HIDDEN))continue;
        if(k>=0)gl_r[k]=r;
        k++;
    }
}
static int gl_cnt(void){return gl_n>GL_N?GL_N:gl_n;}
static int gl_y0(void){return gl_top()+(GL_N-gl_cnt())*gl_step()/2-gl[cur].offset%gl_step();}
static void gl_reveal(int id,int index){
    int y=index*52;
    if(y<gl[id].offset)gl[id].offset=y;
    else if(y+52>gl[id].offset+208)gl[id].offset=y+52-208;
}
static bool gl_clip(lv_area_t *prior){
    *prior=md_l->_clip_area;
    int y=gl_top(),end=y+gl_height()-1;
    if(prior->y2<y||prior->y1>end)return false;
    if(prior->y1<y)md_l->_clip_area.y1=y;
    if(prior->y2>end)md_l->_clip_area.y2=end;
    return true;
}
static void gl_track(void){
    if(!gl_limit())return;
    int h=gl_height(),thumb=h*GL_N/gl_n;
    if(thumb<18)thumb=18;
    int top=gl_top()+(h-thumb)*gl[cur].offset/gl_limit();
    int x=cur==M_PLSET?416:cur==M_DIAG?405:425;
    dl_box(x,gl_top(),3,h,2,dl_c(D_LINE));
    dl_box(x,top,3,thumb,2,dl_c(D_AM));
}

static struct {
    int id,x,y,previous,start,index,velocity;
    uint32_t pressed,last;
    bool active,moved,suppress;
    lv_obj_t *row,*held;
} gs;
static void gl_shift(void *owner,int32_t value){
    if(cur<0||cur>=M_N||owner!=&gl[cur]||ask_o||so_on)return;
    gl_rows();
    int y=gl_clamp(value);
    if(y==gl[cur].offset)return;
    gl[cur].offset=y;
    dp_put(48,gl_top(),432,gl_top()+gl_height()-1);
}
static void gl_fling(void){
    if(!gs.velocity||hal_millis()-gs.last>80)return;
    int start=gl[cur].offset;
    int end=gl_clamp(start+gs.velocity*125/1000);
    if(abs(end-start)<4)return;
    lv_anim_t a;lv_anim_init(&a);
    lv_anim_set_var(&a,&gl[cur]);lv_anim_set_exec_cb(&a,gl_shift);
    lv_anim_set_values(&a,start,end);
    lv_anim_set_duration(&a,260);
    lv_anim_set_path_cb(&a,lv_anim_path_ease_out);
    lv_anim_start(&a);
}
static void gl_cancel(void){
    gs.active=false;
    if(gs.held){
        lv_obj_t *held=gs.held;gs.held=NULL;
        lv_obj_send_event(held,LV_EVENT_RELEASED,NULL);
    }
}
static int gl_pick(int y){
    if(y<gl_top()||y>=gl_top()+gl_height()||y<gl_y0())return -1;
    int i=(y-gl_y0())/gl_step()+gl[cur].offset/gl_step();
    return i<gl_n?i:-1;
}
static void ev_gl(lv_event_t *e){
    lv_event_code_t c=lv_event_get_code(e);
    lv_indev_t *in=lv_indev_active();
    if(!in||ask_o||so_on||hal_touch_count()>1||c==LV_EVENT_PRESS_LOST){
        gl_cancel();return;
    }
    lv_point_t p;lv_indev_get_point(in,&p);
    uint32_t now=hal_millis();
    if(c==LV_EVENT_PRESSED){
        gl_cancel();
        memset(&gs,0,sizeof gs);
        gs.suppress=lv_anim_delete(&gl[cur],gl_shift);
        gl_rows();gs.id=cur;gs.x=p.x;gs.previous=gs.y=p.y;
        gs.active=true;gs.pressed=gs.last=now;gs.start=gl[cur].offset;
        gs.index=gl_pick(p.y);
        if(cur!=M_PLSET&&gs.index>=0)gs.row=gl_r[gs.index-gs.start/gl_step()];
        return;
    }
    if(!gs.active||gs.id!=cur){gl_cancel();return;}
    int dy=gs.y-p.y;
    if(abs(dy)>7||abs(p.x-gs.x)>10){
        if(gs.held){gl_cancel();return;}
        gs.moved=true;
    }
    if(gs.moved){
        if(p.y!=gs.previous){
            uint32_t dt=now-gs.last;
            int speed=(gs.previous-p.y)*1000/(int)(dt<12?12:dt);
            gs.velocity=speed>1550?1550:speed< -1550?-1550:speed;
            gs.last=now;gs.previous=p.y;
        }
        gl_shift(&gl[cur],gs.start+dy);
        if(c==LV_EVENT_RELEASED){gs.active=false;gl_fling();}
        return;
    }
    if(gs.suppress){if(c==LV_EVENT_RELEASED)gl_cancel();return;}
    gl_rows();
    if(gs.index<0||gs.start!=gl[cur].offset||gl_pick(p.y)!=gs.index||
       (cur!=M_PLSET&&gs.row!=gl_r[gs.index-gs.start/gl_step()])){
        gl_cancel();return;
    }
    // No actuator on initial contact. Only a stationary diagnostic hold counts.
    if(gs.row && lv_obj_has_flag(gs.row,LV_OBJ_FLAG_USER_1)){
        if(c==LV_EVENT_RELEASED){gl_cancel();return;}
        if(!gs.held&&now-gs.pressed>=500u&&cur==M_DIAG){
            gs.held=gs.row;lv_obj_send_event(gs.held,LV_EVENT_PRESSED,NULL);
        }
        return;
    }
    if(c!=LV_EVENT_RELEASED)return;
    gs.active=false;
    if(cur==M_PLSET)pl_index_open(gs.index);
    else if(gs.row&&lv_obj_has_flag(gs.row,LV_OBJ_FLAG_CLICKABLE))
        lv_obj_send_event(gs.row,LV_EVENT_CLICKED,NULL);
}
static void gl_touch(lv_obj_t *f,int id){
    lv_obj_t *t=dk_area(f,240,id==M_DIAG?226:218,id==M_DIAG?328:380,
                        id==M_DIAG?190:id==M_PLSET?212:208,NULL,NULL);
    lv_obj_add_flag(t,LV_OBJ_FLAG_PRESS_LOCK);
    lv_obj_add_event_cb(t,ev_gl,LV_EVENT_PRESSED,NULL);
    lv_obj_add_event_cb(t,ev_gl,LV_EVENT_PRESSING,NULL);
    lv_obj_add_event_cb(t,ev_gl,LV_EVENT_RELEASED,NULL);
    lv_obj_add_event_cb(t,ev_gl,LV_EVENT_PRESS_LOST,NULL);
}
