# Registro de experimentos del modelo

Resultados de validación de `train/validacion.py` (skill frente a la climatología del tramo de entrenamiento; RMSE frente
al WRF en unidades físicas: RH %, T K = °C de diferencia, U y V m/s). Copiados de los registros de entrenamiento
(`salidas/*.csv` y `salidas/mezclas1.log` de la rama `modelo-unet`, que no se versionan porque también guardan
predicciones). Solo data oficial de la competencia. Resumen e interpretación: [modelo.md](modelo.md).

- `registro`: corrida de origen. `semilla`: vacía en las mezclas y en `investigacion`, que combinan varias semillas.
- Cortes: abril, mayo, junio y lejano (entrena hasta el 14/05 y evalúa 16–30 de junio); ver modelo.md §2.

| registro | modelo | corte | semilla | skill | skill_RH | skill_T | skill_U | skill_V | rmse_RH | rmse_T | rmse_U | rmse_V |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| barrido1 | plano | mayo | 0 | 0.321 | 0.508 | 0.435 | 0.165 | 0.174 | 9.625 | 0.923 | 1.639 | 1.427 |
| barrido1 | plano | junio | 0 | 0.333 | 0.405 | 0.529 | 0.234 | 0.164 | 10.065 | 0.957 | 1.698 | 1.589 |
| barrido1 | unet_global | mayo | 0 | 0.329 | 0.495 | 0.452 | 0.188 | 0.179 | 9.89 | 0.895 | 1.594 | 1.417 |
| barrido1 | unet_global | junio | 0 | 0.359 | 0.424 | 0.549 | 0.265 | 0.2 | 9.747 | 0.917 | 1.631 | 1.52 |
| barrido1 | unet_ruido | mayo | 0 | 0.255 | 0.45 | 0.269 | 0.161 | 0.142 | 10.771 | 1.194 | 1.648 | 1.481 |
| barrido1 | unet_ruido | junio | 0 | 0.314 | 0.432 | 0.414 | 0.24 | 0.171 | 9.615 | 1.191 | 1.685 | 1.577 |
| barrido1 | unet_drop | mayo | 0 | 0.317 | 0.493 | 0.441 | 0.177 | 0.157 | 9.93 | 0.913 | 1.617 | 1.455 |
| barrido1 | unet_drop | junio | 0 | 0.349 | 0.415 | 0.554 | 0.25 | 0.176 | 9.892 | 0.906 | 1.663 | 1.567 |
| barrido1 | unet_w24 | mayo | 0 | 0.318 | 0.508 | 0.433 | 0.168 | 0.162 | 9.635 | 0.927 | 1.633 | 1.448 |
| barrido1 | unet_w24 | junio | 0 | 0.338 | 0.411 | 0.532 | 0.24 | 0.17 | 9.97 | 0.951 | 1.684 | 1.577 |
| barrido1 | unet_ep15 | mayo | 0 | 0.313 | 0.497 | 0.423 | 0.171 | 0.161 | 9.837 | 0.942 | 1.629 | 1.449 |
| barrido1 | unet_ep15 | junio | 0 | 0.342 | 0.415 | 0.537 | 0.24 | 0.175 | 9.893 | 0.942 | 1.686 | 1.568 |
| barrido1 | unet_ep60 | mayo | 0 | 0.29 | 0.467 | 0.431 | 0.135 | 0.125 | 10.424 | 0.929 | 1.699 | 1.511 |
| barrido1 | unet_ep60 | junio | 0 | 0.352 | 0.423 | 0.547 | 0.254 | 0.183 | 9.758 | 0.922 | 1.653 | 1.553 |
| barrido1 | unet_sin_relieve | mayo | 0 | 0.299 | 0.472 | 0.407 | 0.17 | 0.149 | 10.331 | 0.969 | 1.631 | 1.469 |
| barrido1 | unet_sin_relieve | junio | 0 | 0.347 | 0.416 | 0.544 | 0.249 | 0.178 | 9.888 | 0.927 | 1.665 | 1.562 |
| barrido2 | g_viento | mayo | 0 | 0.332 | 0.498 | 0.451 | 0.193 | 0.184 | 9.824 | 0.896 | 1.585 | 1.409 |
| barrido2 | g_viento | junio | 0 | 0.356 | 0.425 | 0.545 | 0.262 | 0.193 | 9.736 | 0.924 | 1.637 | 1.534 |
| barrido2 | g_k96 | mayo | 0 | 0.329 | 0.511 | 0.441 | 0.191 | 0.174 | 9.57 | 0.913 | 1.588 | 1.426 |
| barrido2 | g_k96 | junio | 0 | 0.353 | 0.418 | 0.542 | 0.262 | 0.189 | 9.854 | 0.932 | 1.636 | 1.543 |
| barrido2 | g_w64 | mayo | 0 | 0.326 | 0.477 | 0.453 | 0.199 | 0.174 | 10.235 | 0.894 | 1.573 | 1.426 |
| barrido2 | g_w64 | junio | 0 | 0.362 | 0.436 | 0.552 | 0.263 | 0.197 | 9.535 | 0.91 | 1.634 | 1.527 |
| barrido2 | g_ep40 | mayo | 0 | 0.33 | 0.506 | 0.451 | 0.189 | 0.175 | 9.666 | 0.898 | 1.593 | 1.424 |
| barrido2 | g_ep40 | junio | 0 | 0.359 | 0.431 | 0.553 | 0.263 | 0.191 | 9.626 | 0.909 | 1.634 | 1.538 |
| barrido3 | g_rec20 | abril | 0 | 0.137 | 0.133 | 0.201 | 0.158 | 0.055 | 8.126 | 0.87 | 1.492 | 1.333 |
| barrido3 | g_rec20 | mayo | 0 | 0.312 | 0.489 | 0.43 | 0.174 | 0.154 | 10.0 | 0.93 | 1.623 | 1.462 |
| barrido3 | g_rec20 | junio | 0 | 0.34 | 0.43 | 0.52 | 0.243 | 0.165 | 9.65 | 0.975 | 1.679 | 1.587 |
| barrido3 | g_rec45 | abril | 0 | 0.14 | 0.13 | 0.216 | 0.159 | 0.054 | 8.154 | 0.853 | 1.492 | 1.335 |
| barrido3 | g_rec45 | mayo | 0 | 0.316 | 0.498 | 0.426 | 0.18 | 0.162 | 9.82 | 0.938 | 1.612 | 1.448 |
| barrido3 | g_rec45 | junio | 0 | 0.354 | 0.435 | 0.544 | 0.253 | 0.183 | 9.553 | 0.927 | 1.657 | 1.554 |
| barrido4 | g_pasado6 | mayo | 0 | 0.33 | 0.501 | 0.459 | 0.186 | 0.174 | 9.772 | 0.883 | 1.6 | 1.426 |
| barrido4 | g_pasado6 | junio | 0 | 0.358 | 0.428 | 0.549 | 0.26 | 0.195 | 9.678 | 0.917 | 1.642 | 1.53 |
| barrido4 | g_pasado12 | mayo | 0 | 0.327 | 0.488 | 0.433 | 0.204 | 0.183 | 10.017 | 0.927 | 1.563 | 1.412 |
| barrido4 | g_pasado12 | junio | 0 | 0.341 | 0.425 | 0.517 | 0.249 | 0.173 | 9.735 | 0.982 | 1.665 | 1.572 |
| barrido4 | g_futuro3 | mayo | 0 | 0.328 | 0.489 | 0.465 | 0.188 | 0.171 | 9.99 | 0.875 | 1.594 | 1.432 |
| barrido4 | g_futuro3 | junio | 0 | 0.361 | 0.435 | 0.562 | 0.258 | 0.19 | 9.563 | 0.89 | 1.645 | 1.54 |
| atencion | atencion | mayo | 0 | 0.273 | 0.438 | 0.403 | 0.127 | 0.122 | 10.99 | 0.975 | 1.715 | 1.516 |
| atencion | atencion | junio | 0 | 0.33 | 0.437 | 0.48 | 0.237 | 0.166 | 9.525 | 1.058 | 1.691 | 1.586 |
| base_gfs | gfs_global | lejano | 0 | 0.342 | 0.483 | 0.548 | 0.201 | 0.138 | 10.914 | 1.047 | 1.841 | 1.753 |
| base_gfs | gfs_global | junio | 0 | 0.375 | 0.443 | 0.581 | 0.275 | 0.199 | 9.418 | 0.852 | 1.607 | 1.524 |
| base_gfs | gfs_global | mayo | 0 | 0.342 | 0.516 | 0.487 | 0.191 | 0.175 | 9.477 | 0.838 | 1.59 | 1.425 |
| base_gfs | unet_global | lejano | 0 | 0.287 | 0.433 | 0.392 | 0.199 | 0.126 | 11.96 | 1.411 | 1.845 | 1.777 |
| base_gfs | unet_global | junio | 0 | 0.353 | 0.417 | 0.54 | 0.262 | 0.192 | 9.863 | 0.935 | 1.636 | 1.537 |
| base_gfs | unet_global | mayo | 0 | 0.326 | 0.496 | 0.44 | 0.191 | 0.178 | 9.852 | 0.915 | 1.59 | 1.42 |
| ensamble | unet_global_s0 | abril |  | 0.148 | 0.142 | 0.221 | 0.167 | 0.063 |  |  |  |  |
| ensamble | unet_global_x3 | abril |  | 0.161 | 0.162 | 0.234 | 0.175 | 0.073 |  |  |  |  |
| ensamble | krr_rbf_hora | abril |  | 0.114 | 0.115 | 0.201 | 0.097 | 0.043 |  |  |  |  |
| ensamble | unet_global_x3*0.6+krr_rbf_hora | abril |  | 0.174 | 0.191 | 0.25 | 0.175 | 0.081 |  |  |  |  |
| ensamble | unet_global_x3*0.7+krr_rbf_hora | abril |  | 0.175 | 0.19 | 0.25 | 0.179 | 0.082 |  |  |  |  |
| ensamble | unet_global_x3*0.8+krr_rbf_hora | abril |  | 0.173 | 0.185 | 0.247 | 0.181 | 0.08 |  |  |  |  |
| ensamble | krr_lin_hora | abril |  | 0.11 | 0.109 | 0.187 | 0.1 | 0.046 |  |  |  |  |
| ensamble | unet_global_x3*0.6+krr_lin_hora | abril |  | 0.174 | 0.186 | 0.252 | 0.179 | 0.08 |  |  |  |  |
| ensamble | unet_global_x3*0.7+krr_lin_hora | abril |  | 0.175 | 0.186 | 0.252 | 0.182 | 0.081 |  |  |  |  |
| ensamble | unet_global_x3*0.8+krr_lin_hora | abril |  | 0.173 | 0.182 | 0.249 | 0.183 | 0.08 |  |  |  |  |
| ensamble | unet_global_s0 | mayo |  | 0.33 | 0.489 | 0.448 | 0.197 | 0.185 |  |  |  |  |
| ensamble | unet_global_x3 | mayo |  | 0.342 | 0.511 | 0.456 | 0.206 | 0.195 |  |  |  |  |
| ensamble | krr_rbf_hora | mayo |  | 0.291 | 0.411 | 0.418 | 0.165 | 0.169 |  |  |  |  |
| ensamble | unet_global_x3*0.6+krr_rbf_hora | mayo |  | 0.338 | 0.485 | 0.459 | 0.205 | 0.203 |  |  |  |  |
| ensamble | unet_global_x3*0.7+krr_rbf_hora | mayo |  | 0.341 | 0.494 | 0.46 | 0.208 | 0.203 |  |  |  |  |
| ensamble | unet_global_x3*0.8+krr_rbf_hora | mayo |  | 0.343 | 0.501 | 0.46 | 0.208 | 0.202 |  |  |  |  |
| ensamble | krr_lin_hora | mayo |  | 0.303 | 0.456 | 0.416 | 0.169 | 0.171 |  |  |  |  |
| ensamble | unet_global_x3*0.6+krr_lin_hora | mayo |  | 0.344 | 0.504 | 0.461 | 0.207 | 0.204 |  |  |  |  |
| ensamble | unet_global_x3*0.7+krr_lin_hora | mayo |  | 0.346 | 0.508 | 0.463 | 0.209 | 0.204 |  |  |  |  |
| ensamble | unet_global_x3*0.8+krr_lin_hora | mayo |  | 0.346 | 0.511 | 0.462 | 0.209 | 0.203 |  |  |  |  |
| ensamble | unet_global_s0 | junio |  | 0.359 | 0.43 | 0.546 | 0.262 | 0.197 |  |  |  |  |
| ensamble | unet_global_x3 | junio |  | 0.372 | 0.447 | 0.557 | 0.278 | 0.206 |  |  |  |  |
| ensamble | krr_rbf_hora | junio |  | 0.34 | 0.437 | 0.515 | 0.25 | 0.156 |  |  |  |  |
| ensamble | unet_global_x3*0.6+krr_rbf_hora | junio |  | 0.374 | 0.463 | 0.553 | 0.281 | 0.199 |  |  |  |  |
| ensamble | unet_global_x3*0.7+krr_rbf_hora | junio |  | 0.376 | 0.462 | 0.556 | 0.282 | 0.203 |  |  |  |  |
| ensamble | unet_global_x3*0.8+krr_rbf_hora | junio |  | 0.376 | 0.458 | 0.557 | 0.282 | 0.205 |  |  |  |  |
| ensamble | krr_lin_hora | junio |  | 0.325 | 0.417 | 0.499 | 0.238 | 0.145 |  |  |  |  |
| ensamble | unet_global_x3*0.6+krr_lin_hora | junio |  | 0.369 | 0.457 | 0.548 | 0.276 | 0.196 |  |  |  |  |
| ensamble | unet_global_x3*0.7+krr_lin_hora | junio |  | 0.372 | 0.457 | 0.552 | 0.278 | 0.201 |  |  |  |  |
| ensamble | unet_global_x3*0.8+krr_lin_hora | junio |  | 0.373 | 0.456 | 0.555 | 0.279 | 0.204 |  |  |  |  |
| investigacion | base | mayo |  | 0.342 | 0.511 | 0.456 | 0.206 | 0.195 |  |  |  |  |
| investigacion | base RH,T + viento esp. U,V | mayo |  | 0.341 | 0.511 | 0.456 | 0.207 | 0.19 |  |  |  |  |
| investigacion | base + 50% viento esp. en U,V | mayo |  | 0.345 | 0.511 | 0.456 | 0.213 | 0.202 |  |  |  |  |
| investigacion | pseudo x1 | mayo |  | 0.345 | 0.518 | 0.456 | 0.207 | 0.198 |  |  |  |  |
| investigacion | base + pseudo x1 (50/50) | mayo |  | 0.346 | 0.516 | 0.458 | 0.21 | 0.2 |  |  |  |  |
| investigacion | base | junio |  | 0.372 | 0.447 | 0.557 | 0.278 | 0.206 |  |  |  |  |
| investigacion | base RH,T + viento esp. U,V | junio |  | 0.375 | 0.447 | 0.557 | 0.284 | 0.212 |  |  |  |  |
| investigacion | base + 50% viento esp. en U,V | junio |  | 0.377 | 0.447 | 0.557 | 0.287 | 0.216 |  |  |  |  |
| investigacion | pseudo x1 | junio |  | 0.368 | 0.445 | 0.552 | 0.272 | 0.201 |  |  |  |  |
| investigacion | base + pseudo x1 (50/50) | junio |  | 0.373 | 0.449 | 0.557 | 0.278 | 0.207 |  |  |  |  |

## Mezclas de semillas y variantes (`mezclas1.log`)

```
corte                       abril    mayo   junio
mezcla                                           
unet_global x1             0.1483  0.3296  0.3589
unet_global x3             0.1613  0.3420  0.3718
unet_global x5             0.1642  0.3458  0.3735
g_w64 x1                   0.1403  0.3265  0.3622
g_w64 x3                   0.1612  0.3443  0.3744
todas                      0.1665  0.3480  0.3764
unet_global x3 + g_w64 x3  0.1655  0.3467  0.3763
                           skill_RH  skill_T  skill_U  skill_V
mezcla                                                        
unet_global x1                0.430    0.546    0.262    0.197
unet_global x3                0.447    0.557    0.278    0.206
unet_global x5                0.454    0.557    0.278    0.205
g_w64 x1                      0.438    0.555    0.261    0.195
g_w64 x3                      0.455    0.556    0.277    0.209
todas                         0.457    0.559    0.280    0.209
unet_global x3 + g_w64 x3     0.455    0.559    0.281    0.211
```
