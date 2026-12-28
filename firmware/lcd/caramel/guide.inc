    if(k==PL_NAME){
        int d=abs(dx)>abs(dy)?(dx<0?1:2):(dy<0?4:3);
        bool scale=abs(pl_g.y-277)<=22&&abs(pl_g.x-240)<56;
        int active=dx*dx+dy*dy>=44*44?d:pl_g.moved||(!scale&&elapsed>=420)?5:0;
        if(c==LV_EVENT_PRESSING){
            if(active!=pl_direction){pl_direction=active;dp_all();}
            return;
        }
        if(c!=LV_EVENT_RELEASED)return;
        pl_g.alive=false;pl_direction=0;dp_all();
        if(active==5||g_nk_safe)return;
        if(!active){
            if(scale){if(elapsed>=420)ev_h_set_hold(NULL);else ev_h_tare(NULL);}
            else if(abs(pl_g.y-209)<=33&&abs(pl_g.x-240)<=33&&elapsed<420)ev_h_set(NULL);
            return;
        }
        if(!hv.pf||ctrl_status()->act!=ACT_NONE||ctrl_steam_running()||!ctrl_paddle_at_zero())return;
        if(d==1)pl_toggle_pi();
        else if(d==2)show(M_SMART);
        else if(d==3)home_edge_open();
        else{ev_h_prof(NULL);if(cur==M_PROF){p_tab=TAB_HIST;p_hk=0;prof_values();}}
        return;
    }
    if(c!=LV_EVENT_RELEASED)return;
    pl_g.alive=false;
    if(k==PL_BRIM||k==PL_BPRE){
        if(!pl_g.moved){bw_rim_tap();return;}
        float t;
        if(k==PL_BRIM)t=70+28*(atan2f(240-p.y,240-p.x)*57.29578f-4)/74;
        else if(abs(dx)>abs(dy))t=70+28*(p.x-(cur==M_BRSTEP?92:80))/66.f;
        else t=bp()->temp-dy/7.f;
        t=roundf(fminf(98,fmaxf(70,t)));
        if(cur==M_BRSTEP)bs_tm_set(t);else if(cur==M_BREWING&&!bw_st)bw_tmp(t);
        page_values(cur);
    }
}
