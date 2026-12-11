% sub_0001
constraint mark[2] >= 1 /\ mark[2] <= 16;
constraint mark[n]-mark[n-1] >= 17 /\ mark[n]-mark[n-1] <= 32;
