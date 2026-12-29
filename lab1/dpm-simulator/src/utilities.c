#include "../inc/utilities.h"

int parse_args(int argc, char *argv[], char *fwl, psm_t *psm, dpm_policy_t
        *selected_policy, dpm_timeout_params *tparams, dpm_history_params
        *hparams)
{
    int cur = 1;

    tparams->target_state = PSM_STATE_IDLE;
    while(cur < argc) {

        // idle \ sleep
        if(strcmp(argv[cur], "-ts") == 0) {
            if(argc > cur + 1) {
                cur++;
                if(strcmp(argv[cur], "idle") == 0) {
                    tparams->target_state = PSM_STATE_IDLE;
                } else if(strcmp(argv[cur], "sleep") == 0) {
                    tparams->target_state = PSM_STATE_SLEEP;
                } else {
                    printf("[error] -ts accepts only 'idle' or 'sleep'\n");
                    return 0;
                }
            }
            else return 0;
        }

        if(strcmp(argv[cur], "-help") == 0) {
            print_command_line();
            return 0;
        }

        // set policy to timeout and get timeout value
        if(strcmp(argv[cur], "-t") == 0) {
            *selected_policy = DPM_TIMEOUT;
            if(argc > cur + 1) {
                tparams->timeout = atof(argv[++cur]);
            }
            else return	0;
        }

        //flag -te per fare policy dpm timeout extra point 
        if (strcmp(argv[cur], "-te") == 0) {
            *selected_policy = DPM_TIMEOUT_EXTRA;
            if (argc > cur + 2) {
                tparams->timeout = atof(argv[++cur]);
                tparams->timeout_extra = atof(argv[++cur]);
                //check perchè timeout per sleep è sempre maggiore di timeout per idle
                if (tparams->timeout_extra <= tparams->timeout) {
                    printf("[error] timeout_sleep must be greater than timeout_idle\n");
                    return 0;
                }
            } else {
                return 0;
            }
        }

        // set policy to history based and get parameters and thresholds
        if(strcmp(argv[cur], "-h") == 0) {
            *selected_policy = DPM_HISTORY;
            if(argc > cur + DPM_HIST_WIND_SIZE + 3){
                int i;
                for(i = 0; i < DPM_HIST_WIND_SIZE+1; i++) {
                    hparams->alpha[i] = atof(argv[++cur]);
                }
                hparams->threshold[0] = atof(argv[++cur]);
                hparams->threshold[1] = atof(argv[++cur]);
            } else return 0;
        }

        // set name of file for the power state machine
        if(strcmp(argv[cur], "-psm") == 0) {
            if(argc <= cur + 1 || !psm_read(psm, argv[++cur]))
                return 0;
        }

        // set name of file for the workload
        if(strcmp(argv[cur], "-wl") == 0)
        {
            if(argc > cur + 1)
            {
                strcpy(fwl, argv[++cur]);
            }
            else return	0;
        }

        else if (strcmp(argv[cur], "-ha") == 0) {
            *selected_policy = DPM_HISTORY_ACTIVE;
            if (argc > cur + 2) {
                hparams->threshold[0] = atof(argv[++cur]); 
                cur++;
                if (strcmp(argv[cur], "idle") == 0) {
                    hparams->short_state = PSM_STATE_IDLE;
                } else if (strcmp(argv[cur], "run") == 0) {
                    hparams->short_state = PSM_STATE_RUN;
                } else {
                    return 0;
                }
            } else {
                return 0;
            }
        }

        cur ++;
    }
    return 1;
}

void print_command_line(){
	printf("\n******************************************************************************\n");
	printf(" DPM simulator: \n");
	printf("\t-t <timeout>: timeout of the timeout policy\n");
	printf("\t-ts <idle|sleep>: low-power state entered at timeout (default: idle)\n");
    printf("\t-te <t_idle> <t_sleep>: two-stage timeout policy (extra point) (RUN->IDLE->RUN->SLEEP)\n");
	printf("\t-h <Value1> …<Value5> <Threshold1> <Threshold2>: history-based policy \n");
	printf("\t   <Value1-5> value of coefficients\n");
	printf("\t   <Threshold1-2> predicted time thresholds\n");
	printf("\t-psm <psm filename>: the power state machine file\n");
	printf("\t-wl <wl filename>: the workload file\n");
    printf("\t-ha <thr_active> <idle|run>: active-duration history policy\n");
	printf("******************************************************************************\n\n");
}
