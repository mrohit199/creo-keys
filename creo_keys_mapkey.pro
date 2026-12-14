! >>>>> CREO-KEYS-MAPKEYS BEGIN v0.2.0 >>>>> managed by Creo Keys install - do not edit between BEGIN and END
! ck   Creo Keys  Opens the Creo Keys page in Creo's browser. Keep it loaded (collapse the panel)
!                 so the left-hand keys follow part / assembly / drawing / sketch.
mapkey ck @MAPKEY_NAMECreo Keys: switch the left-hand mapkeys with the Creo mode;@MAPKEY_LABELCreo Keys;\
mapkey(continued) ~ Select `main_dlg_cur` `PHTLeft.ProExplorerTab` 1 `PHTLeft.Folders`;\
mapkey(continued) ~ Activate `main_dlg_cur` `workspace_pb`;\
mapkey(continued) ~ FocusIn `main_dlg_cur` `opt_EMBED_BROWSER_TB_SAB_LAYOUT`;\
mapkey(continued) ~ Input `main_dlg_cur` `opt_EMBED_BROWSER_TB_SAB_LAYOUT` `http://127.0.0.1:8796/creo`;\
mapkey(continued) ~ Update `main_dlg_cur` `opt_EMBED_BROWSER_TB_SAB_LAYOUT` `http://127.0.0.1:8796/creo`;\
mapkey(continued) ~ Close `main_dlg_cur` `opt_EMBED_BROWSER_TB_SAB_LAYOUT`;\
mapkey(continued) ~ Activate `main_dlg_cur` `opt_EMBED_BROWSER_TB_SAB_LAYOUT`;\
mapkey(continued) ~ FocusOut `main_dlg_cur` `opt_EMBED_BROWSER_TB_SAB_LAYOUT`;
! <<<<< CREO-KEYS-MAPKEYS END <<<<<
